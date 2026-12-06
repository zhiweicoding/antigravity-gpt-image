"""Unit and integration tests for GPT Image Studio MCP server, catalog, and image client."""

from __future__ import annotations

import base64
import io
import json
import stat
from pathlib import Path

import httpx
import pytest
from PIL import Image

import catalog
import image_client
import server as srv
from settings import (
    load_creations,
    load_favorites,
    public_settings_summary,
    redact_secret,
    resolve_api_config,
    set_data_dir,
    settings_path,
    update_settings,
)


def _make_png_bytes(width: int = 32, height: int = 32, color: tuple[int, int, int] = (20, 120, 220)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


def test_settings_security_masking_and_priority(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    set_data_dir(tmp_path)
    zhient_env = tmp_path / "local.env"
    zhient_env.write_text(
        'ZHIENT_BASE_URL="https://example.invalid/v1"\nZHIENT_API_KEY="sk-test-local-123456"\nZHIENT_DEFAULT_MODEL="gpt-image-2.6-sunburst"\n',
        encoding="utf-8",
    )

    monkeypatch.delenv("GPT_IMAGE_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ZHIENT_API_KEY", raising=False)

    # 1. Falls back to local .env when settings/env unset
    res_zhient = resolve_api_config(zhient_env_path=zhient_env)
    assert res_zhient["api_key_configured"] is True
    assert res_zhient["api_key_source"] == "zhient_env"
    assert res_zhient["base_url"] == "https://example.invalid/v1"
    assert res_zhient["default_model"] == "gpt-image-2.6-sunburst"

    # 2. Explicit env overrides zhient .env
    monkeypatch.setenv("GPT_IMAGE_API_KEY", "sk-env-secret-abcdef")
    res_env = resolve_api_config(zhient_env_path=zhient_env)
    assert res_env["api_key_source"] == "env"
    assert res_env["api_key"] == "sk-env-secret-abcdef"

    # 3. Explicit settings.json overrides everything and saves with 0o600
    update_settings({"base_url": "https://custom.endpoint/v1/", "api_key": "sk-settings-key-9999", "default_size": "16:9"})
    res_cfg = resolve_api_config(zhient_env_path=zhient_env)
    assert res_cfg["api_key_source"] == "settings"
    assert res_cfg["base_url"] == "https://custom.endpoint/v1"
    assert res_cfg["default_size"] == "16:9"
    mode = stat.S_IMODE(settings_path().stat().st_mode)
    assert mode == 0o600

    # 4. Public summary never exposes raw key and redacts secrets
    summary = public_settings_summary(zhient_env_path=zhient_env)
    assert "api_key" not in summary
    assert summary["api_key_masked"].startswith("sk-se")
    assert "sk-settings-key-9999" not in json.dumps(summary)
    assert "sk-settings-key-9999" not in redact_secret("Error with sk-settings-key-9999 failed", "sk-settings-key-9999")

    # 5. Validation errors
    with pytest.raises(ValueError):
        update_settings({"base_url": "ftp://invalid.host"})
    with pytest.raises(ValueError):
        update_settings({"default_size": "4:5"})


def test_showcase_catalog_categories_search_and_pagination(tmp_path: Path):
    set_data_dir(tmp_path)
    meta = catalog.get_showcase_meta()
    assert meta["total_cases"] >= 500
    assert len(meta["categories"]) == 13
    assert meta["featured_count"] >= 20
    assert meta["edit_count"] >= 40

    page1 = catalog.query_showcase(offset=0, limit=12)
    assert page1["ok"] is True
    assert len(page1["items"]) == 12
    assert page1["has_more"] is True
    assert page1["items"][0]["featured"] is True

    posters = catalog.query_showcase(category="Posters & Typography", limit=50)
    assert posters["total"] > 50
    assert all(item["category"] == "Posters & Typography" for item in posters["items"])

    edit_only = catalog.query_showcase(edit_only=True, limit=100)
    assert edit_only["total"] >= 40
    assert all(item["needs_ref"] is True for item in edit_only["items"])

    search_res = catalog.query_showcase(search="anime", limit=20)
    assert search_res["total"] >= 1

    fav_res = catalog.query_showcase(favorites_only=True, favorite_ids=[str(page1["items"][0]["id"])])
    assert fav_res["total"] == 1


@pytest.mark.asyncio
async def test_mocked_generate_and_edit_with_fallbacks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    set_data_dir(tmp_path)
    out_dir = tmp_path / "outputs"
    png_bytes = _make_png_bytes(64, 64, (10, 180, 110))
    b64_png = base64.b64encode(png_bytes).decode("ascii")

    calls: list[dict[str, object]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        raw_bytes = await request.aread()
        if request.url.path.endswith("/images/generations"):
            body = json.loads(raw_bytes.decode("utf-8"))
            calls.append({"path": request.url.path, "size": body.get("size")})
            # Simulate fallback when size=1024x1024 fails once, or verify 16:9->1536x1024 crop
            if body.get("size") == "1024x1024":
                return httpx.Response(400, json={"error": "unsupported size"})
            return httpx.Response(200, json={"data": [{"b64_json": b64_png, "revised_prompt": "mock revised"}]})

        if request.url.path.endswith("/images/edits"):
            raw_body = raw_bytes.decode("latin1")
            calls.append({"path": request.url.path, "has_array": 'name="image[]"' in raw_body, "has_single": 'name="image"' in raw_body})
            if 'name="image[]"' in raw_body:
                return httpx.Response(400, json={"error": "use single image field"})
            return httpx.Response(200, json={"data": [{"b64_json": b64_png}]})

        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    orig_async_client = httpx.AsyncClient

    def patched_client(*args, **kwargs):
        kwargs["transport"] = transport
        return orig_async_client(*args, **kwargs)

    monkeypatch.setattr(image_client.httpx, "AsyncClient", patched_client)

    # 1. Test generate with fallback size + 16:9 Lanczos crop/resize to 1920x1080
    gen_out = out_dir / "gen_test.png"
    res_gen = await image_client.run_generate_one(
        base_url="https://mock.api/v1",
        api_key="sk-mock",
        model="gpt-image-2.6-flare",
        prompt="test landscape",
        size="16:9",
        out_path=gen_out,
    )
    assert res_gen["ok"] is True
    assert res_gen["final_size"] == "1920x1080"
    assert res_gen["revised_prompt"] == "mock revised"
    assert gen_out.is_file()
    with Image.open(gen_out) as im:
        assert im.size == (1920, 1080)

    # Test size fallback when 1024x1024 returns 400 -> retries 1536x1024
    gen_fb = out_dir / "gen_fb.png"
    res_fb = await image_client.run_generate_one(
        base_url="https://mock.api/v1",
        api_key="sk-mock",
        model="gpt-image-2.6-flare",
        prompt="fallback test",
        size="1024x1024",
        out_path=gen_fb,
    )
    assert res_fb["requested_size"] == "1536x1024"

    # 2. Test multi-ref edit with image[] -> image fallback
    ref1 = tmp_path / "ref1.png"
    ref2 = tmp_path / "ref2.png"
    ref1.write_bytes(png_bytes)
    ref2.write_bytes(png_bytes)
    edit_out = out_dir / "edit_test.png"
    res_edit = await image_client.run_edit_one(
        base_url="https://mock.api/v1",
        api_key="sk-mock",
        model="gpt-image-2.6-flare",
        prompt="combine ref1 and ref2",
        ref_paths=[ref1, ref2],
        size="auto",
        out_path=edit_out,
    )
    assert res_edit["ok"] is True
    assert res_edit["field_mode"] == "single"
    assert res_edit["refs"] == ["ref1.png", "ref2.png"]
    assert edit_out.is_file()


@pytest.mark.asyncio
async def test_mcp_tools_studio_payload_upload_and_favorites(tmp_path: Path):
    set_data_dir(tmp_path)
    out_dir = tmp_path / "out"
    update_settings({"default_out_dir": str(out_dir)})

    # 1. open_gpt_image_studio payload size stays compact (< 200 KB) and valid
    studio_res = await srv.open_gpt_image_studio()
    assert not studio_res.is_error
    sc = studio_res.structured_content
    assert sc is not None
    assert sc["ok"] is True
    assert sc["showcase_meta"]["total_cases"] >= 500
    assert len(sc["initial_showcase"]["items"]) == 24
    payload_bytes = len(json.dumps(sc, ensure_ascii=False).encode("utf-8"))
    assert payload_bytes < 200_000

    # 2. studio_html includes CSP and valid HTML
    html = srv.studio_html()
    assert "<html" in html.lower()
    assert "GPT Image 画布" in html

    # 3. Upload + preview + full image
    png_b64 = base64.b64encode(_make_png_bytes(48, 36, (200, 90, 40))).decode("ascii")
    up = await srv.app_upload_input_file(filename="sample ref.png", data_base64=f"data:image/png;base64,{png_b64}")
    assert not up.is_error
    saved = Path(up.structured_content["local_path"])
    assert saved.is_file()

    prev = await srv.app_get_media_preview(str(saved))
    assert not prev.is_error
    assert prev.structured_content["data_uri"].startswith("data:image/jpeg;base64,")

    full = await srv.app_get_full_image(str(saved))
    assert not full.is_error
    assert full.structured_content["data_uri"].startswith("data:image/png;base64,")

    bad = await srv.app_upload_input_file(filename="bad.exe", data_base64=png_b64)
    assert bad.is_error

    # 4. Favorites toggle
    t1 = await srv.app_toggle_favorite(target_type="case", target_id="550")
    assert not t1.is_error
    assert t1.structured_content["added"] is True
    assert "550" in load_favorites()["cases"]

    t2 = await srv.app_toggle_favorite(target_type="case", target_id="550")
    assert t2.structured_content["added"] is False
    assert "550" not in load_favorites()["cases"]

    # 5. Creation append + delete
    from settings import append_creation

    append_creation({"id": "cr_demo1", "kind": "generate", "prompt": "demo", "model": "gpt-image-2.6-flare", "size": "auto", "local_path": str(saved), "created_at": "2026-12-06T00:00:00Z"})
    assert len(load_creations()) == 1
    del_res = await srv.app_delete_creation("cr_demo1", delete_file=False)
    assert not del_res.is_error
    assert len(load_creations()) == 0
