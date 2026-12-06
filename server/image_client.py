"""OpenAI-compatible image generation/editing client, async job manager, and safe image cache."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import mimetypes
import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import httpx
from PIL import Image

from settings import append_creation, append_job_history, load_job_history, redact_secret

STATIC_IMAGE_MODELS: list[str] = [
    "gpt-image-2.6-flare",
    "gpt-image-2.6-sunburst",
    "gpt-image-2.6",
    "gpt-image-2.5-flare",
    "gpt-image-2.5-sunburst",
    "gpt-image-2",
    "gpt-image-1.5",
    "gpt-image-1",
]

SIZE_PRESETS: dict[str, tuple[str, int, int]] = {
    "auto": ("auto", 0, 0),
    "1024x1024": ("1024x1024", 0, 0),
    "1:1": ("1024x1024", 0, 0),
    "1536x1024": ("1536x1024", 0, 0),
    "3:2": ("1536x1024", 0, 0),
    "1024x1536": ("1024x1536", 0, 0),
    "2:3": ("1024x1536", 0, 0),
    "16:9": ("1536x1024", 1920, 1080),
    "9:16": ("1024x1536", 1080, 1920),
}

_MAX_PREVIEW_FILE_BYTES = 20 * 1024 * 1024
_MAX_FULL_IMAGE_BYTES = 15 * 1024 * 1024


def resolve_size_preset(size: str, target_width: int = 0, target_height: int = 0) -> tuple[str, int, int]:
    """Map user size preset + optional explicit dimensions into (api_size, target_w, target_h)."""
    s = (size or "auto").strip()
    api_size, preset_w, preset_h = SIZE_PRESETS.get(s, (s or "auto", 0, 0))
    tw = int(target_width or 0)
    th = int(target_height or 0)
    if tw > 0 and th > 0:
        return api_size, tw, th
    return api_size, preset_w, preset_h


def _dedup_sizes(size: str) -> list[str | None]:
    raw: list[str | None] = []
    s = (size or "").strip()
    if s and s.lower() != "auto":
        raw.append(s)
    if "1536x1024" not in raw:
        raw.append("1536x1024")
    raw.append(None)
    return raw


def _resolve_out_path(output_path: str, out_dir: Path, prefix: str, index: int = 0, total: int = 1) -> Path:
    if output_path and output_path.strip():
        base = Path(os.path.expanduser(output_path.strip()))
        if total > 1:
            stem = base.stem
            suffix = base.suffix or ".png"
            p = base.with_name(f"{stem}_{index + 1}{suffix}")
        else:
            p = base
    else:
        out_dir.mkdir(parents=True, exist_ok=True)
        suffix_idx = f"_{index + 1}" if total > 1 else ""
        p = out_dir / f"{prefix}_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}{suffix_idx}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _save_decoded_image_sync(
    raw_bytes: bytes,
    out_path: Path,
    target_width: int = 0,
    target_height: int = 0,
    crop_y_bias: float = 0.35,
) -> tuple[tuple[int, int], tuple[int, int]]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(f".{out_path.name}.{uuid.uuid4().hex[:6]}.tmp")
    try:
        with Image.open(io.BytesIO(raw_bytes)) as im:
            im = im.convert("RGB")
            rw, rh = im.size
            if target_width > 0 and target_height > 0:
                target_ratio = target_width / target_height
                cur_ratio = rw / rh
                if abs(cur_ratio - target_ratio) > 0.01:
                    if cur_ratio < target_ratio:
                        crop_h = max(1, int(round(rw / target_ratio)))
                        bias = max(0.0, min(1.0, crop_y_bias))
                        top = max(0, min(rh - crop_h, int(round((rh - crop_h) * bias))))
                        im = im.crop((0, top, rw, top + crop_h))
                    else:
                        crop_w = max(1, int(round(rh * target_ratio)))
                        left = max(0, (rw - crop_w) // 2)
                        im = im.crop((left, 0, left + crop_w, rh))
                im = im.resize((target_width, target_height), Image.Resampling.LANCZOS)
                im.save(tmp_path, format="PNG")
                os.replace(tmp_path, out_path)
                return (rw, rh), (target_width, target_height)
            im.save(tmp_path, format="PNG")
            os.replace(tmp_path, out_path)
            return (rw, rh), (rw, rh)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


async def _decode_and_save(
    resp_json: dict[str, Any],
    out_path: Path,
    client: httpx.AsyncClient,
    api_key: str,
    target_width: int = 0,
    target_height: int = 0,
    crop_y_bias: float = 0.35,
) -> tuple[tuple[int, int], tuple[int, int]]:
    items = resp_json.get("data") or []
    if not items:
        raise RuntimeError(redact_secret(f"Empty data array in API response: {resp_json}", api_key))
    item = items[0]
    if item.get("b64_json"):
        raw_bytes = base64.b64decode(item["b64_json"])
    elif item.get("url"):
        img_resp = await client.get(str(item["url"]), headers={"User-Agent": "Mozilla/5.0"}, timeout=180.0)
        img_resp.raise_for_status()
        raw_bytes = img_resp.content
    else:
        raise RuntimeError(f"API response item missing b64_json and url: {list(item.keys())}")

    return await asyncio.to_thread(
        _save_decoded_image_sync,
        raw_bytes,
        out_path,
        target_width,
        target_height,
        crop_y_bias,
    )


async def fetch_image_models(base_url: str, api_key: str) -> dict[str, Any]:
    """Query {base_url}/models and return filtered image model IDs with static fallback."""
    if not api_key:
        return {
            "ok": True,
            "source": "static",
            "models": list(STATIC_IMAGE_MODELS),
            "note": "API key not configured; showing default model catalog.",
        }
    url = f"{base_url.rstrip('/')}/models"
    t0 = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            resp = await client.get(url, headers={"Authorization": f"Bearer {api_key}"})
        elapsed = round(time.monotonic() - t0, 2)
        if resp.status_code >= 400:
            return {
                "ok": False,
                "source": "static",
                "models": list(STATIC_IMAGE_MODELS),
                "error": redact_secret(f"HTTP {resp.status_code}: {resp.text[:400]}", api_key),
                "elapsed_s": elapsed,
            }
        data = resp.json()
        all_ids = [str(m.get("id") or "") for m in (data.get("data") or []) if m.get("id")]
        image_ids = [
            m
            for m in all_ids
            if any(k in m.lower() for k in ("image", "sunburst", "flare", "dall", "flux", "gpt-image"))
        ]
        if not image_ids:
            image_ids = list(STATIC_IMAGE_MODELS)
        return {
            "ok": True,
            "source": "live",
            "models": image_ids,
            "all_models_count": len(all_ids),
            "elapsed_s": elapsed,
        }
    except Exception as exc:
        return {
            "ok": False,
            "source": "static",
            "models": list(STATIC_IMAGE_MODELS),
            "error": redact_secret(str(exc), api_key),
            "elapsed_s": round(time.monotonic() - t0, 2),
        }


def _is_fatal_auth_error(msg: str) -> bool:
    low = msg.lower()
    return "http 401" in low or "http 403" in low or "invalid token" in low or "unauthorized" in low


async def run_generate_one(
    *,
    base_url: str,
    api_key: str,
    model: str,
    prompt: str,
    size: str,
    out_path: Path,
    target_width: int = 0,
    target_height: int = 0,
    crop_y_bias: float = 0.35,
    client: Optional[httpx.AsyncClient] = None,
) -> dict[str, Any]:
    if not api_key:
        raise RuntimeError("API Key 未配置。请在右上角「设置」中配置 OpenAI 兼容密钥或环境变量。")

    api_size, eff_tw, eff_th = resolve_size_preset(size, target_width, target_height)
    url = f"{base_url.rstrip('/')}/images/generations"
    attempts: list[dict[str, Any]] = []

    owns_client = client is None
    hc = client or httpx.AsyncClient(timeout=240.0, follow_redirects=True)
    try:
        for sz in _dedup_sizes(api_size):
            payload: dict[str, Any] = {"model": model, "prompt": prompt, "n": 1}
            if sz:
                payload["size"] = sz
            t0 = time.monotonic()
            try:
                resp = await hc.post(
                    url,
                    json=payload,
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    timeout=240.0,
                )
                if resp.status_code >= 400:
                    raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:800]}")
                elapsed = round(time.monotonic() - t0, 2)
                raw_sz, fin_sz = await _decode_and_save(
                    resp.json(),
                    out_path,
                    hc,
                    api_key,
                    target_width=eff_tw,
                    target_height=eff_th,
                    crop_y_bias=crop_y_bias,
                )
                revised = ((resp.json().get("data") or [{}])[0]).get("revised_prompt")
                return {
                    "ok": True,
                    "output_path": str(out_path),
                    "model": model,
                    "requested_size": sz or "auto",
                    "raw_size": f"{raw_sz[0]}x{raw_sz[1]}",
                    "final_size": f"{fin_sz[0]}x{fin_sz[1]}",
                    "width": fin_sz[0],
                    "height": fin_sz[1],
                    "elapsed_s": elapsed,
                    "revised_prompt": revised,
                }
            except Exception as exc:
                msg = redact_secret(str(exc), api_key)
                attempts.append({"size": sz, "error": msg})
                if _is_fatal_auth_error(msg):
                    break
        raise RuntimeError(f"图片生成失败 ({model}): {attempts[-1]['error'] if attempts else 'unknown error'}")
    finally:
        if owns_client:
            await hc.aclose()


async def run_edit_one(
    *,
    base_url: str,
    api_key: str,
    model: str,
    prompt: str,
    ref_paths: list[Path],
    size: str,
    out_path: Path,
    target_width: int = 0,
    target_height: int = 0,
    crop_y_bias: float = 0.35,
    client: Optional[httpx.AsyncClient] = None,
) -> dict[str, Any]:
    if not api_key:
        raise RuntimeError("API Key 未配置。请在右上角「设置」中配置 OpenAI 兼容密钥或环境变量。")
    if not ref_paths:
        raise ValueError("编辑模式至少需要 1 张参考图")
    for rp in ref_paths:
        if not rp.is_file():
            raise FileNotFoundError(f"参考图不存在：{rp}")

    api_size, eff_tw, eff_th = resolve_size_preset(size, target_width, target_height)
    url = f"{base_url.rstrip('/')}/images/edits"
    attempts: list[dict[str, Any]] = []
    ref_bytes = [(p.name, p.read_bytes(), mimetypes.guess_type(p.name)[0] or "image/png") for p in ref_paths]

    combos: list[tuple[str, str | None]] = []
    for sz in _dedup_sizes(api_size):
        combos.append(("array", sz))
        combos.append(("single", sz))

    owns_client = client is None
    hc = client or httpx.AsyncClient(timeout=240.0, follow_redirects=True)
    try:
        for fmode, sz in combos:
            field_key = "image[]" if fmode == "array" else "image"
            data_fields: dict[str, str] = {"model": model, "prompt": prompt, "n": "1"}
            if sz:
                data_fields["size"] = sz
            files_payload = [(field_key, (fname, content, ctype)) for fname, content, ctype in ref_bytes]
            t0 = time.monotonic()
            try:
                resp = await hc.post(
                    url,
                    data=data_fields,
                    files=files_payload,
                    headers={"Authorization": f"Bearer {api_key}"},
                    timeout=240.0,
                )
                if resp.status_code >= 400:
                    raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:800]}")
                elapsed = round(time.monotonic() - t0, 2)
                raw_sz, fin_sz = await _decode_and_save(
                    resp.json(),
                    out_path,
                    hc,
                    api_key,
                    target_width=eff_tw,
                    target_height=eff_th,
                    crop_y_bias=crop_y_bias,
                )
                revised = ((resp.json().get("data") or [{}])[0]).get("revised_prompt")
                return {
                    "ok": True,
                    "output_path": str(out_path),
                    "model": model,
                    "refs": [p.name for p in ref_paths],
                    "field_mode": fmode,
                    "requested_size": sz or "auto",
                    "raw_size": f"{raw_sz[0]}x{raw_sz[1]}",
                    "final_size": f"{fin_sz[0]}x{fin_sz[1]}",
                    "width": fin_sz[0],
                    "height": fin_sz[1],
                    "elapsed_s": elapsed,
                    "revised_prompt": revised,
                }
            except Exception as exc:
                msg = redact_secret(str(exc), api_key)
                attempts.append({"field_mode": fmode, "size": sz, "error": msg})
                if _is_fatal_auth_error(msg):
                    break
        raise RuntimeError(f"图片编辑失败 ({model}): {attempts[-1]['error'] if attempts else 'unknown error'}")
    finally:
        if owns_client:
            await hc.aclose()


@dataclass
class ImageJobRecord:
    id: str
    kind: str  # generate | edit
    prompt: str
    model: str
    size: str
    count: int
    summary: str
    status: str = "running"  # running | succeeded | failed | cancelled
    started_at: str = ""
    finished_at: Optional[str] = None
    completed_count: int = 0
    output_paths: list[str] = field(default_factory=list)
    creation_ids: list[str] = field(default_factory=list)
    reference_images: list[str] = field(default_factory=list)
    source_case_id: int = 0
    error: str = ""
    _started_mono: float = 0.0
    _task: Optional[asyncio.Task[None]] = None

    def to_dict(self) -> dict[str, Any]:
        elapsed = (
            round(time.monotonic() - self._started_mono, 1)
            if self.status == "running" and self._started_mono
            else self._finished_elapsed()
        )
        return {
            "id": self.id,
            "kind": self.kind,
            "prompt": self.prompt,
            "model": self.model,
            "size": self.size,
            "count": self.count,
            "completed_count": self.completed_count,
            "summary": self.summary,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "elapsed_seconds": elapsed,
            "output_paths": list(self.output_paths),
            "creation_ids": list(self.creation_ids),
            "reference_images": list(self.reference_images),
            "source_case_id": self.source_case_id,
            "error": self.error,
        }

    def _finished_elapsed(self) -> float:
        if not self.started_at or not self.finished_at:
            return 0.0
        try:
            t0 = datetime.fromisoformat(self.started_at).timestamp()
            t1 = datetime.fromisoformat(self.finished_at).timestamp()
            return round(max(0.0, t1 - t0), 1)
        except Exception:
            return 0.0


class ImageJobManager:
    """In-process async job manager for multi-image generation and editing."""

    def __init__(self) -> None:
        self._jobs: dict[str, ImageJobRecord] = {}
        self._done_events: dict[str, asyncio.Event] = {}

    def known_output_paths(self) -> set[str]:
        paths: set[str] = set()
        for job in self._jobs.values():
            for p in job.output_paths:
                if p:
                    paths.add(str(Path(p).resolve()))
        for entry in load_job_history():
            for p in entry.get("output_paths") or []:
                if isinstance(p, str) and p:
                    paths.add(str(Path(p).resolve()))
        return paths

    def get_job(self, job_id: str) -> Optional[dict[str, Any]]:
        job = self._jobs.get(job_id)
        if job:
            return job.to_dict()
        for entry in load_job_history():
            if str(entry.get("id") or "") == job_id:
                return entry
        return None

    def list_jobs(self, limit: int = 25) -> list[dict[str, Any]]:
        seen: set[str] = set()
        rows: list[dict[str, Any]] = []
        for job in sorted(self._jobs.values(), key=lambda j: j.started_at, reverse=True):
            rows.append(job.to_dict())
            seen.add(job.id)
        for entry in load_job_history():
            jid = str(entry.get("id") or "")
            if jid and jid not in seen:
                rows.append(entry)
                seen.add(jid)
        rows.sort(key=lambda r: str(r.get("started_at") or ""), reverse=True)
        return rows[:limit]

    async def start_job(
        self,
        *,
        kind: str,
        prompt: str,
        model: str,
        size: str,
        count: int,
        base_url: str,
        api_key: str,
        out_dir: Path,
        out_file: str = "",
        target_width: int = 0,
        target_height: int = 0,
        reference_images: list[str] | None = None,
        source_case_id: int = 0,
        on_creation: Optional[Callable[[dict[str, Any]], None]] = None,
    ) -> ImageJobRecord:
        safe_count = max(1, min(int(count or 1), 4))
        refs = [str(Path(os.path.expanduser(p)).resolve()) for p in (reference_images or []) if str(p).strip()]
        if kind == "edit":
            if not refs:
                raise ValueError("编辑模式至少需要 1 张参考图。")
            for rp in refs:
                if not Path(rp).is_file():
                    raise FileNotFoundError(f"参考图不存在：{rp}")

        job_id = uuid.uuid4().hex[:8]
        short_prompt = " ".join((prompt or "").split())[:64]
        prefix = "编辑" if kind == "edit" else "生成"
        job = ImageJobRecord(
            id=job_id,
            kind=kind,
            prompt=prompt.strip(),
            model=model,
            size=size,
            count=safe_count,
            summary=f"{prefix}: {short_prompt}",
            status="running",
            started_at=datetime.now(timezone.utc).isoformat(),
            reference_images=refs,
            source_case_id=int(source_case_id or 0),
            _started_mono=time.monotonic(),
        )
        self._jobs[job_id] = job
        ev = asyncio.Event()
        self._done_events[job_id] = ev

        async def _run_one(idx: int, client: httpx.AsyncClient) -> dict[str, Any]:
            dest = _resolve_out_path(out_file, out_dir, "edit" if kind == "edit" else "gen", idx, safe_count)
            if kind == "edit":
                res = await run_edit_one(
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    prompt=job.prompt,
                    ref_paths=[Path(r) for r in refs],
                    size=size,
                    out_path=dest,
                    target_width=target_width,
                    target_height=target_height,
                    client=client,
                )
            else:
                res = await run_generate_one(
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    prompt=job.prompt,
                    size=size,
                    out_path=dest,
                    target_width=target_width,
                    target_height=target_height,
                    client=client,
                )
            creation = {
                "id": f"cr_{uuid.uuid4().hex[:10]}",
                "job_id": job_id,
                "kind": kind,
                "prompt": job.prompt,
                "revised_prompt": res.get("revised_prompt") or "",
                "model": model,
                "size": size,
                "final_size": res.get("final_size") or "",
                "width": res.get("width") or 0,
                "height": res.get("height") or 0,
                "local_path": res["output_path"],
                "reference_images": refs,
                "source_case_id": job.source_case_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "elapsed_s": res.get("elapsed_s") or 0.0,
            }
            append_creation(creation)
            if on_creation:
                on_creation(creation)
            job.output_paths.append(res["output_path"])
            job.creation_ids.append(creation["id"])
            job.completed_count = len(job.output_paths)
            return res

        async def _runner() -> None:
            errors: list[str] = []
            try:
                async with httpx.AsyncClient(timeout=240.0, follow_redirects=True) as client:
                    results = await asyncio.gather(
                        *[_run_one(i, client) for i in range(safe_count)],
                        return_exceptions=True,
                    )
                for r in results:
                    if isinstance(r, Exception):
                        errors.append(redact_secret(str(r), api_key))
                if job.output_paths:
                    job.status = "succeeded"
                    if errors:
                        job.error = f"部分生成失败 ({len(errors)}/{safe_count}): {errors[0]}"
                else:
                    job.status = "failed"
                    job.error = errors[0] if errors else "生成失败"
            except asyncio.CancelledError:
                job.status = "cancelled"
                job.error = "已取消"
                raise
            except Exception as exc:
                job.status = "failed"
                job.error = redact_secret(str(exc), api_key)
            finally:
                job.finished_at = datetime.now(timezone.utc).isoformat()
                append_job_history(job.to_dict())
                ev.set()

        job._task = asyncio.create_task(_runner())
        return job

    async def wait_for_job(self, job_id: str, timeout: float = 240.0) -> Optional[dict[str, Any]]:
        ev = self._done_events.get(job_id)
        if ev is not None:
            try:
                await asyncio.wait_for(ev.wait(), timeout=timeout)
            except asyncio.TimeoutError:
                pass
        return self.get_job(job_id)

    async def cancel_job(self, job_id: str) -> dict[str, Any]:
        job = self._jobs.get(job_id)
        if not job:
            return {"ok": False, "error": f"Job not found: {job_id}"}
        if job.status != "running" or job._task is None:
            return {"ok": False, "error": f"Job {job_id} is not running ({job.status})."}
        job._task.cancel()
        try:
            await job._task
        except asyncio.CancelledError:
            pass
        return {"ok": True, "job": job.to_dict()}


def _is_path_allowed(target: Path, allowed_exact: set[str], allowed_dirs: list[Path]) -> bool:
    try:
        resolved = target.resolve()
    except OSError:
        return False
    if str(resolved) in allowed_exact:
        return True
    for d in allowed_dirs:
        try:
            dr = d.resolve()
        except OSError:
            continue
        if resolved == dr or dr in resolved.parents:
            return True
    return False


def _encode_image_bytes(raw_path: Path, thumbs_dir: Path, *, max_px: int = 640, full: bool = False) -> dict[str, Any]:
    if not raw_path.is_file():
        return {"ok": False, "error": f"文件不存在：{raw_path}"}
    st = raw_path.stat()
    if full:
        if st.st_size > _MAX_FULL_IMAGE_BYTES:
            return {"ok": False, "error": "原图过大，请直接在访达中打开查看。"}
        mime = mimetypes.guess_type(raw_path.name)[0] or "image/png"
        b64 = base64.b64encode(raw_path.read_bytes()).decode("ascii")
        with Image.open(raw_path) as im:
            w, h = im.size
        return {"ok": True, "data_uri": f"data:{mime};base64,{b64}", "width": w, "height": h}

    if st.st_size > _MAX_PREVIEW_FILE_BYTES:
        return {"ok": False, "error": "图片超过 20 MB，跳过缩略图预览。"}

    thumbs_dir.mkdir(parents=True, exist_ok=True)
    key_raw = f"{raw_path}:{st.st_mtime_ns}:{st.st_size}:{max_px}"
    thumb_path = thumbs_dir / f"{hashlib.sha1(key_raw.encode()).hexdigest()}.jpg"

    if thumb_path.is_file():
        b64 = base64.b64encode(thumb_path.read_bytes()).decode("ascii")
        with Image.open(thumb_path) as im:
            w, h = im.size
        return {"ok": True, "data_uri": f"data:image/jpeg;base64,{b64}", "width": w, "height": h}

    with Image.open(raw_path) as im:
        im = im.convert("RGB")
        im.thumbnail((max(120, min(max_px, 1280)), max(120, min(max_px, 1280))), Image.Resampling.LANCZOS)
        w, h = im.size
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=86, optimize=True)
        jpg_bytes = buf.getvalue()
    thumb_path.write_bytes(jpg_bytes)
    b64 = base64.b64encode(jpg_bytes).decode("ascii")
    return {"ok": True, "data_uri": f"data:image/jpeg;base64,{b64}", "width": w, "height": h}


def load_safe_image_preview(
    local_path: str,
    allowed_exact: set[str],
    allowed_dirs: list[Path],
    thumbs_dir: Path,
    *,
    max_px: int = 640,
    full: bool = False,
) -> dict[str, Any]:
    if not local_path or not local_path.strip():
        return {"ok": False, "error": "缺少文件路径"}
    p = Path(os.path.expanduser(local_path.strip()))
    if not _is_path_allowed(p, allowed_exact, allowed_dirs):
        return {"ok": False, "error": "访问路径不在允许的画布媒体目录中"}
    try:
        return _encode_image_bytes(p.resolve(), thumbs_dir, max_px=max_px, full=full)
    except Exception as exc:
        return {"ok": False, "error": f"读取图片预览失败：{exc}"}


async def fetch_and_cache_showcase_image(
    case: dict[str, Any],
    cache_dir: Path,
    thumbs_dir: Path,
    *,
    full: bool = False,
) -> dict[str, Any]:
    """Download and locally cache a showcase image, returning a base64 data URI."""
    img_file = Path(str(case.get("image_file") or f"case_{case.get('id', 0)}.jpg")).name
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached_path = (cache_dir / img_file).resolve()

    if not cached_path.is_file() or cached_path.stat().st_size == 0:
        urls = [str(case.get("image_url") or ""), str(case.get("image_fallback_url") or "")]
        last_err = "No image URL"
        async with httpx.AsyncClient(timeout=25.0, follow_redirects=True) as client:
            for u in urls:
                if not u.startswith("https://"):
                    continue
                try:
                    resp = await client.get(u, headers={"User-Agent": "agr-image-studio/0.1"})
                    if resp.status_code == 200 and resp.content:
                        tmp = cached_path.with_name(f".{cached_path.name}.{uuid.uuid4().hex[:6]}.tmp")
                        tmp.write_bytes(resp.content)
                        os.replace(tmp, cached_path)
                        last_err = ""
                        break
                    last_err = f"HTTP {resp.status_code}"
                except Exception as exc:
                    last_err = str(exc)
        if not cached_path.is_file():
            return {"ok": False, "error": f"加载参考案例图片失败：{last_err}"}

    res = await asyncio.to_thread(_encode_image_bytes, cached_path, thumbs_dir, max_px=560, full=full)
    if res.get("ok"):
        res["local_path"] = str(cached_path)
    return res
