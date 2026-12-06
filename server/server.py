"""GPT Image Studio MCP App Server — OpenAI-compatible Image Generation, Multi-Ref Editing & Prompt Gallery."""

from __future__ import annotations

import argparse
import asyncio
import base64
import logging
import os
import platform
import re
import subprocess
import sys
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional

from mcp import types
from mcp.server.mcpserver import MCPServer

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from catalog import (  # noqa: E402
    get_showcase_case,
    get_showcase_meta,
    query_showcase,
    sync_showcase_from_github,
)
from formatters import (  # noqa: E402
    format_job_text,
    format_overview_text,
    format_showcase_text,
)
from image_client import (  # noqa: E402
    STATIC_IMAGE_MODELS,
    ImageJobManager,
    fetch_and_cache_showcase_image,
    fetch_image_models,
    load_safe_image_preview,
)
from settings import (  # noqa: E402
    PLUGIN_ROOT,
    delete_creation,
    get_data_dir,
    load_creations,
    load_favorites,
    public_settings_summary,
    resolve_api_config,
    set_data_dir,
    toggle_favorite,
    update_settings,
)

logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format="%(asctime)s [gpt-image-studio] %(levelname)s %(message)s",
)
logger = logging.getLogger("gpt-image-studio")

DEFAULT_HTML_PATH = PLUGIN_ROOT / "ui" / "dist" / "studio.html"
APP_URI = "ui://gpt-image-studio/studio.html"

PANE_META = {
    "ui": {"resourceUri": APP_URI},
    "com.google.antigravity/ui": {
        "entrypoints": [
            {"type": "aux_pane", "title": "GPT Image 画布"},
            {"type": "global", "title": "GPT Image 画布"},
        ]
    },
}
MODEL_AND_APP_META = {"ui": {"visibility": ["model", "app"]}}
APP_ONLY_META = {"ui": {"visibility": ["app"]}}

job_manager = ImageJobManager()
_allowed_media_paths: set[str] = set()


@asynccontextmanager
async def _lifespan(_server: MCPServer):
    yield {"job_manager": job_manager}


mcp = MCPServer("gpt-image-studio", lifespan=_lifespan)


def _error_result(message: str, extra: Optional[dict[str, Any]] = None) -> types.CallToolResult:
    payload: dict[str, Any] = {"ok": False, "error": message}
    if extra:
        payload.update(extra)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=message)],
        structured_content=payload,
        is_error=True,
    )


def _ok_result(text: str, payload: dict[str, Any]) -> types.CallToolResult:
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)],
        structured_content=payload,
    )


def _annotate_creations(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        lp = str(item.get("local_path") or "").strip()
        if lp:
            p = Path(lp)
            exists = p.is_file()
            item["local_exists"] = exists
            if exists:
                try:
                    _allowed_media_paths.add(str(p.resolve()))
                except OSError:
                    pass
        else:
            item["local_exists"] = False
        out.append(item)
    return out


async def _collect_studio_state(
    *,
    initial_view: str = "canvas",
    initial_category: str = "all",
    refresh_models: bool = False,
    notice: str = "",
) -> dict[str, Any]:
    resolved = resolve_api_config()
    models = list(resolved.get("cached_models") or [])
    if refresh_models or (not models and resolved["api_key_configured"]):
        res = await fetch_image_models(resolved["base_url"], resolved["api_key"])
        models = list(res.get("models") or STATIC_IMAGE_MODELS)
        if res.get("ok") and res.get("source") == "live":
            try:
                update_settings({"cached_models": models})
            except Exception:
                pass
    if not models:
        models = list(STATIC_IMAGE_MODELS)

    default_model = resolved["default_model"]
    if default_model and default_model not in models:
        models = [default_model, *models]

    creations = _annotate_creations(load_creations())
    favorites = load_favorites()
    showcase_meta = get_showcase_meta()
    initial_showcase = query_showcase(
        category=initial_category or "all",
        offset=0,
        limit=24,
    )

    return {
        "ok": True,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "initial_view": initial_view or "canvas",
        "initial_category": initial_category or "all",
        "settings": public_settings_summary(),
        "models": models,
        "showcase_meta": showcase_meta,
        "initial_showcase": initial_showcase,
        "creations": creations,
        "favorites": favorites,
        "jobs": job_manager.list_jobs(limit=25),
        "notice": notice,
    }


@mcp.resource(
    APP_URI,
    name="GPT Image 画布",
    mime_type="text/html;profile=mcp-app",
    meta={
        "ui": {
            "prefersBorder": False,
            "csp": {
                "resourceDomains": [
                    "https://cdn.jsdelivr.net",
                    "https://raw.githubusercontent.com",
                ]
            },
        }
    },
)
def studio_html() -> str:
    html_path = Path(os.environ.get("GPT_IMAGE_STUDIO_HTML", str(DEFAULT_HTML_PATH)))
    if not html_path.exists():
        return (
            "<!doctype html><html><body style='font-family:system-ui;padding:24px'>"
            "<h3>GPT Image 画布 UI bundle missing</h3>"
            "<p>Run <code>cd ui &amp;&amp; npm install &amp;&amp; npm run build</code> to generate <code>ui/dist/studio.html</code>.</p>"
            "</body></html>"
        )
    return html_path.read_text(encoding="utf-8")


@mcp.tool(
    name="open_gpt_image_studio",
    title="GPT Image 画布",
    description="Open the interactive GPT Image Canvas (side pane & sidebar) with a central prompt/reference composer, Text-to-Image generation, multi-reference Image Editing, local creations gallery, and 546+ categorized open-source prompt templates.",
    meta=PANE_META,
)
async def open_gpt_image_studio(
    view: str = "canvas",
    category: str = "all",
) -> types.CallToolResult:
    state = await _collect_studio_state(initial_view=view, initial_category=category)
    return _ok_result(format_overview_text(state), state)


@mcp.tool(
    name="gpt_image_generate",
    title="Generate Image with GPT Image",
    description="Generate 1-4 images from a text prompt using the configured OpenAI-compatible /v1/images/generations endpoint.",
    meta=MODEL_AND_APP_META,
)
async def gpt_image_generate(
    prompt: str,
    model: str = "",
    size: str = "auto",
    count: int = 1,
    target_width: int = 0,
    target_height: int = 0,
    out_file: str = "",
    source_case_id: int = 0,
    wait: bool = False,
    wait_timeout_sec: int = 240,
) -> types.CallToolResult:
    clean_prompt = (prompt or "").strip()
    if not clean_prompt:
        return _error_result("prompt 不能为空。")

    resolved = resolve_api_config()
    if not resolved["api_key_configured"]:
        return _error_result("API Key 未配置。请在 GPT Image 画布设置中输入 API Key 或配置环境变量。")

    eff_model = (model or "").strip() or resolved["default_model"]
    eff_size = (size or "").strip() or resolved["default_size"] or "auto"
    out_dir = Path(os.path.expanduser(resolved["default_out_dir"]))

    try:
        job = await job_manager.start_job(
            kind="generate",
            prompt=clean_prompt,
            model=eff_model,
            size=eff_size,
            count=count,
            base_url=resolved["base_url"],
            api_key=resolved["api_key"],
            out_dir=out_dir,
            out_file=out_file,
            target_width=target_width,
            target_height=target_height,
            source_case_id=source_case_id,
        )
    except (ValueError, FileNotFoundError) as exc:
        return _error_result(str(exc))

    if wait:
        final = await job_manager.wait_for_job(job.id, timeout=float(max(10, min(wait_timeout_sec, 600))))
        if not final:
            return _error_result(f"Job {job.id} disappeared")
        if final.get("status") == "failed":
            return _error_result(format_job_text(final), {"ok": False, "job": final})
        return _ok_result(format_job_text(final), {"ok": True, "job": final})

    snap = job.to_dict()
    return _ok_result(f"已启动生图任务 [{snap['id']}]（{eff_model}，{snap['count']} 张）。", {"ok": True, "job": snap})


@mcp.tool(
    name="gpt_image_edit",
    title="Edit Image with GPT Image",
    description="Generate or edit 1-4 images conditioned on 1 or more local reference images via /v1/images/edits.",
    meta=MODEL_AND_APP_META,
)
async def gpt_image_edit(
    prompt: str,
    reference_images: list[str],
    model: str = "",
    size: str = "auto",
    count: int = 1,
    target_width: int = 0,
    target_height: int = 0,
    out_file: str = "",
    source_case_id: int = 0,
    wait: bool = False,
    wait_timeout_sec: int = 240,
) -> types.CallToolResult:
    clean_prompt = (prompt or "").strip()
    if not clean_prompt:
        return _error_result("prompt 不能为空。")
    if not reference_images:
        return _error_result("编辑模式至少需要 1 张参考图路径。")

    resolved = resolve_api_config()
    if not resolved["api_key_configured"]:
        return _error_result("API Key 未配置。请在 GPT Image 画布设置中输入 API Key 或配置环境变量。")

    eff_model = (model or "").strip() or resolved["default_model"]
    eff_size = (size or "").strip() or resolved["default_size"] or "auto"
    out_dir = Path(os.path.expanduser(resolved["default_out_dir"]))

    try:
        job = await job_manager.start_job(
            kind="edit",
            prompt=clean_prompt,
            model=eff_model,
            size=eff_size,
            count=count,
            base_url=resolved["base_url"],
            api_key=resolved["api_key"],
            out_dir=out_dir,
            out_file=out_file,
            target_width=target_width,
            target_height=target_height,
            reference_images=reference_images,
            source_case_id=source_case_id,
        )
    except (ValueError, FileNotFoundError) as exc:
        return _error_result(str(exc))

    if wait:
        final = await job_manager.wait_for_job(job.id, timeout=float(max(10, min(wait_timeout_sec, 600))))
        if not final:
            return _error_result(f"Job {job.id} disappeared")
        if final.get("status") == "failed":
            return _error_result(format_job_text(final), {"ok": False, "job": final})
        return _ok_result(format_job_text(final), {"ok": True, "job": final})

    snap = job.to_dict()
    return _ok_result(
        f"已启动图片编辑任务 [{snap['id']}]（{eff_model}，参考图 {len(reference_images)} 张）。",
        {"ok": True, "job": snap},
    )


@mcp.tool(
    name="gpt_image_job_status",
    title="GPT Image Job Status",
    description="Check status, elapsed time, completed outputs, and errors for a job_id or all recent jobs.",
    meta=MODEL_AND_APP_META,
)
async def gpt_image_job_status(job_id: str = "") -> types.CallToolResult:
    if job_id.strip():
        jid = job_id.strip()
        job = job_manager.get_job(jid)
        if not job:
            return _error_result(f"Job not found: {jid}")
        return _ok_result(format_job_text(job), {"ok": True, "job": job})
    jobs = job_manager.list_jobs(limit=25)
    running = sum(1 for j in jobs if j.get("status") == "running")
    creations = _annotate_creations(load_creations())
    return _ok_result(
        f"GPT Image jobs: {running} running, {len(jobs)} tracked.",
        {"ok": True, "jobs": jobs, "creations": creations},
    )


@mcp.tool(
    name="gpt_image_cancel_job",
    title="Cancel GPT Image Job",
    description="Cancel a running GPT Image generation or editing job cleanly.",
    meta=MODEL_AND_APP_META,
)
async def gpt_image_cancel_job(job_id: str) -> types.CallToolResult:
    res = await job_manager.cancel_job(job_id.strip())
    if not res.get("ok"):
        return _error_result(str(res.get("error") or "Cancel failed"), res)
    return _ok_result(f"已中止任务 {job_id.strip()}", res)


@mcp.tool(
    name="gpt_image_list_models",
    title="List GPT Image Models",
    description="List available image models from the configured OpenAI-compatible /v1/models endpoint.",
    meta=MODEL_AND_APP_META,
)
async def gpt_image_list_models(force_refresh: bool = False) -> types.CallToolResult:
    resolved = resolve_api_config()
    if not force_refresh and resolved.get("cached_models"):
        models = list(resolved["cached_models"])
        return _ok_result(
            f"Image models (cached): {', '.join(models)}",
            {"ok": True, "source": "cache", "models": models, "default_model": resolved["default_model"]},
        )
    res = await fetch_image_models(resolved["base_url"], resolved["api_key"])
    models = list(res.get("models") or STATIC_IMAGE_MODELS)
    if res.get("ok") and res.get("source") == "live":
        try:
            update_settings({"cached_models": models})
        except Exception:
            pass
    return _ok_result(
        f"Image models ({res.get('source')}): {', '.join(models)}",
        {
            "ok": bool(res.get("ok")),
            "source": res.get("source"),
            "models": models,
            "default_model": resolved["default_model"],
            "error": res.get("error", ""),
        },
    )


@mcp.tool(
    name="gpt_image_list_showcase",
    title="Browse Prompt Showcase",
    description="Search and filter the categorized open-source GPT Image prompt showcase library.",
    meta=MODEL_AND_APP_META,
)
async def gpt_image_list_showcase(
    category: str = "all",
    search: str = "",
    featured_only: bool = False,
    edit_only: bool = False,
    favorites_only: bool = False,
    offset: int = 0,
    limit: int = 24,
) -> types.CallToolResult:
    favs = load_favorites()
    res = query_showcase(
        category=category,
        search=search,
        featured_only=featured_only,
        edit_only=edit_only,
        favorites_only=favorites_only,
        favorite_ids=favs.get("cases") or [],
        offset=offset,
        limit=limit,
    )
    return _ok_result(format_showcase_text(res), res)


@mcp.tool(
    name="gpt_image_list_creations",
    title="List Local Creations",
    description="List locally generated or edited images saved by GPT Image 画布.",
    meta=MODEL_AND_APP_META,
)
async def gpt_image_list_creations(
    search: str = "",
    favorites_only: bool = False,
    limit: int = 40,
) -> types.CallToolResult:
    rows = _annotate_creations(load_creations())
    fav_set = set(load_favorites().get("creations") or [])
    q = (search or "").strip().lower()
    filtered: list[dict[str, Any]] = []
    for r in rows:
        if favorites_only and str(r.get("id") or "") not in fav_set:
            continue
        if q:
            hay = f"{r.get('prompt', '')} {r.get('model', '')} {r.get('local_path', '')}".lower()
            if q not in hay:
                continue
        filtered.append(r)
    capped = filtered[: max(1, min(int(limit), 200))]
    return _ok_result(f"本地作品共 {len(capped)} 张。", {"ok": True, "total": len(filtered), "items": capped})


# ---------------------------------------------------------------------------
# App-Only Tools (called by Studio UI iframe; hidden from model context)
# ---------------------------------------------------------------------------


def _allowed_media_scope() -> tuple[set[str], list[Path]]:
    resolved = resolve_api_config()
    allowed_dirs = [
        Path(os.path.expanduser(resolved["default_out_dir"])),
        get_data_dir() / "uploads",
        get_data_dir() / "showcase_cache",
    ]
    allowed_exact = set(_allowed_media_paths) | job_manager.known_output_paths()
    return allowed_exact, allowed_dirs


@mcp.tool(
    name="app_get_state",
    title="Studio Refresh State",
    description="App-only state refresh for GPT Image 画布 UI.",
    meta=APP_ONLY_META,
)
async def app_get_state(refresh_models: bool = False) -> types.CallToolResult:
    state = await _collect_studio_state(refresh_models=refresh_models)
    return _ok_result("ok", state)


@mcp.tool(
    name="app_get_media_preview",
    title="Studio Thumbnail Preview",
    description="App-only safe thumbnail loader for local creations and uploaded references.",
    meta=APP_ONLY_META,
)
async def app_get_media_preview(local_path: str, max_px: int = 640) -> types.CallToolResult:
    allowed_exact, allowed_dirs = _allowed_media_scope()
    thumbs_dir = get_data_dir() / "thumbs"
    res = await asyncio.to_thread(
        load_safe_image_preview,
        local_path,
        allowed_exact,
        allowed_dirs,
        thumbs_dir,
        max_px=max_px,
        full=False,
    )
    if not res.get("ok"):
        return _error_result(str(res.get("error") or "Preview unavailable"), res)
    return _ok_result("ok", res)


@mcp.tool(
    name="app_get_full_image",
    title="Studio Full Image",
    description="App-only full-resolution image reader for the lightbox viewer.",
    meta=APP_ONLY_META,
)
async def app_get_full_image(local_path: str) -> types.CallToolResult:
    allowed_exact, allowed_dirs = _allowed_media_scope()
    thumbs_dir = get_data_dir() / "thumbs"
    res = await asyncio.to_thread(
        load_safe_image_preview,
        local_path,
        allowed_exact,
        allowed_dirs,
        thumbs_dir,
        full=True,
    )
    if not res.get("ok"):
        return _error_result(str(res.get("error") or "Image unavailable"), res)
    return _ok_result("ok", res)


@mcp.tool(
    name="app_get_showcase_image",
    title="Studio Cached Showcase Image",
    description="App-only fallback loader that fetches and caches a showcase image locally as a data URI.",
    meta=APP_ONLY_META,
)
async def app_get_showcase_image(case_id: int, full: bool = False) -> types.CallToolResult:
    case = get_showcase_case(case_id)
    if not case:
        return _error_result(f"未找到案例 #{case_id}")
    cache_dir = get_data_dir() / "showcase_cache"
    thumbs_dir = get_data_dir() / "thumbs"
    res = await fetch_and_cache_showcase_image(case, cache_dir, thumbs_dir, full=full)
    if not res.get("ok"):
        return _error_result(str(res.get("error") or "Showcase image unavailable"), res)
    if res.get("local_path"):
        _allowed_media_paths.add(str(res["local_path"]))
    return _ok_result("ok", res)


@mcp.tool(
    name="app_stage_showcase_as_ref",
    title="Stage Showcase Image as Reference",
    description="App-only helper that downloads/caches a showcase image into uploads so it can be edited immediately.",
    meta=APP_ONLY_META,
)
async def app_stage_showcase_as_ref(case_id: int) -> types.CallToolResult:
    case = get_showcase_case(case_id)
    if not case:
        return _error_result(f"未找到案例 #{case_id}")
    cache_dir = get_data_dir() / "showcase_cache"
    thumbs_dir = get_data_dir() / "thumbs"
    res = await fetch_and_cache_showcase_image(case, cache_dir, thumbs_dir, full=False)
    if not res.get("ok") or not res.get("local_path"):
        return _error_result(str(res.get("error") or "无法获取案例图片"), res)

    src = Path(str(res["local_path"]))
    uploads_dir = get_data_dir() / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    dest = (uploads_dir / f"case_{case_id}_{uuid.uuid4().hex[:6]}{src.suffix or '.jpg'}").resolve()
    await asyncio.to_thread(dest.write_bytes, src.read_bytes())
    _allowed_media_paths.add(str(dest))
    return _ok_result(
        f"Staged case #{case_id} as reference",
        {
            "ok": True,
            "local_path": str(dest),
            "filename": src.name,
            "preview_data_uri": res.get("data_uri") or "",
            "case": case,
        },
    )


_UPLOAD_ALLOWED_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
_UPLOAD_MAX_BYTES = 20 * 1024 * 1024


@mcp.tool(
    name="app_upload_input_file",
    title="Studio Upload Reference Image",
    description="App-only helper that stages a dragged, selected, or pasted reference image into plugin uploads storage.",
    meta=APP_ONLY_META,
)
async def app_upload_input_file(filename: str, data_base64: str) -> types.CallToolResult:
    raw_name = Path(filename or "ref.png").name
    ext = Path(raw_name).suffix.lower()
    if ext not in _UPLOAD_ALLOWED_EXTS:
        return _error_result(f"不支持的图片格式 ({ext or '无后缀'})，支持 PNG/JPG/WebP/GIF/BMP。")

    payload_b64 = (data_base64 or "").strip()
    if "," in payload_b64 and payload_b64.startswith("data:"):
        payload_b64 = payload_b64.split(",", 1)[1]
    if not payload_b64:
        return _error_result("文件内容为空。")

    try:
        raw_bytes = base64.b64decode(payload_b64, validate=False)
    except Exception as exc:
        return _error_result(f"图片解码失败：{exc}")

    if not raw_bytes:
        return _error_result("文件内容为空。")
    if len(raw_bytes) > _UPLOAD_MAX_BYTES:
        return _error_result("单张参考图不能超过 20 MB。")

    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(raw_name).stem).strip("._")[:64] or "ref"
    uploads_dir = get_data_dir() / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    dest = (uploads_dir / f"{uuid.uuid4().hex[:10]}_{safe_stem}{ext}").resolve()
    await asyncio.to_thread(dest.write_bytes, raw_bytes)
    _allowed_media_paths.add(str(dest))

    return _ok_result(
        f"Uploaded {raw_name}",
        {
            "ok": True,
            "local_path": str(dest),
            "filename": raw_name,
            "size_bytes": len(raw_bytes),
        },
    )


@mcp.tool(
    name="app_toggle_favorite",
    title="Toggle Favorite",
    description="App-only helper to bookmark or unbookmark a showcase case or local creation.",
    meta=APP_ONLY_META,
)
async def app_toggle_favorite(
    target_type: Literal["case", "creation"],
    target_id: str,
) -> types.CallToolResult:
    try:
        added, favorites = toggle_favorite(target_type, target_id)
    except ValueError as exc:
        return _error_result(str(exc))
    return _ok_result("ok", {"ok": True, "added": added, "favorites": favorites})


@mcp.tool(
    name="app_delete_creation",
    title="Delete Local Creation",
    description="App-only helper to remove a creation record (and optionally its local file).",
    meta=APP_ONLY_META,
)
async def app_delete_creation(creation_id: str, delete_file: bool = False) -> types.CallToolResult:
    deleted, remaining = delete_creation(creation_id, delete_file=delete_file)
    if not deleted:
        return _error_result(f"未找到作品记录：{creation_id}")
    return _ok_result("ok", {"ok": True, "creations": _annotate_creations(remaining)})


def _open_path_in_os(target: Path) -> None:
    system = platform.system()
    if system == "Darwin":
        subprocess.Popen(["open", str(target)])
    elif system == "Windows":
        os.startfile(str(target))  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", str(target)])


@mcp.tool(
    name="app_open_folder",
    title="Reveal Folder or Open Image",
    description="App-only helper to reveal the output folder, file parent folder, or open a generated image in the OS default viewer.",
    meta=APP_ONLY_META,
)
async def app_open_folder(
    target: Literal["output", "file_parent", "file"] = "output",
    file_path: str = "",
) -> types.CallToolResult:
    resolved = resolve_api_config()
    out_dir = Path(os.path.expanduser(resolved["default_out_dir"])).resolve()
    if target == "output":
        out_dir.mkdir(parents=True, exist_ok=True)
        folder = out_dir
    else:
        raw = Path(os.path.expanduser(file_path.strip())).resolve() if file_path.strip() else out_dir
        allowed_exact, allowed_dirs = _allowed_media_scope()
        is_allowed = str(raw) in allowed_exact or raw == out_dir or any(
            d.resolve() in raw.parents for d in allowed_dirs if d.exists()
        )
        if not is_allowed:
            return _error_result("只能打开输出目录或已记录的画布图片。")
        folder = raw if (target == "file" and raw.is_file()) else (raw.parent if raw.is_file() else raw)

    if not folder.exists():
        return _error_result(f"路径不存在：{folder}")
    try:
        await asyncio.to_thread(_open_path_in_os, folder)
    except Exception as exc:
        return _error_result(f"打开失败：{exc}", {"path": str(folder)})
    return _ok_result(f"Opened {folder}", {"ok": True, "path": str(folder)})


@mcp.tool(
    name="app_update_settings",
    title="Studio Update Settings",
    description="App-only settings persistence for GPT Image 画布.",
    meta=APP_ONLY_META,
)
async def app_update_settings(
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    clear_api_key: bool = False,
    default_model: Optional[str] = None,
    default_size: Optional[str] = None,
    default_out_dir: Optional[str] = None,
) -> types.CallToolResult:
    try:
        update_settings(
            {
                "base_url": base_url,
                "api_key": api_key,
                "clear_api_key": clear_api_key,
                "default_model": default_model,
                "default_size": default_size,
                "default_out_dir": default_out_dir,
            }
        )
    except ValueError as exc:
        return _error_result(str(exc))

    state = await _collect_studio_state(notice="设置已保存")
    return _ok_result("Settings updated", {"ok": True, "state": state})


@mcp.tool(
    name="app_test_connection",
    title="Test API Connection & Refresh Models",
    description="App-only helper to verify the configured API endpoint and refresh available image models.",
    meta=APP_ONLY_META,
)
async def app_test_connection() -> types.CallToolResult:
    resolved = resolve_api_config()
    if not resolved["api_key_configured"]:
        return _error_result("API Key 未配置，请先填入密钥。")
    res = await fetch_image_models(resolved["base_url"], resolved["api_key"])
    if not res.get("ok"):
        return _error_result(str(res.get("error") or "连接测试失败"), res)
    models = list(res.get("models") or STATIC_IMAGE_MODELS)
    update_settings({"cached_models": models})
    state = await _collect_studio_state(notice=f"连接成功，已发现 {len(models)} 个生图模型（{res.get('elapsed_s', 0)}s）")
    return _ok_result("ok", {"ok": True, "result": res, "state": state})


@mcp.tool(
    name="app_sync_showcase",
    title="Sync GitHub Showcase Catalog",
    description="App-only helper to pull the latest curated prompt cases from freestylefly/awesome-gpt-image-2.",
    meta=APP_ONLY_META,
)
async def app_sync_showcase() -> types.CallToolResult:
    try:
        res = await sync_showcase_from_github()
    except Exception as exc:
        return _error_result(f"同步灵感广场失败：{exc}")
    state = await _collect_studio_state(notice=f"已同步 {res['total_cases']} 条开源提示词案例")
    return _ok_result("ok", {"ok": True, "sync": res, "state": state})


def main() -> None:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--data-dir", dest="data_dir", default=None)
    args, _ = parser.parse_known_args()
    data_dir = args.data_dir or os.environ.get("GPT_IMAGE_STUDIO_DATA_DIR")
    if data_dir:
        set_data_dir(data_dir)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
