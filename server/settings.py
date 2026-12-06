"""Persistent plugin settings, API resolution, creations, favorites, and job history in ${PLUGIN_DATA}."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_OUT_DIR = str(Path.home() / "Pictures" / "gpt-image-canvas")
DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-image-2.6-flare"
ALLOWED_SIZES = {"auto", "1024x1024", "1536x1024", "1024x1536", "16:9", "9:16"}
MAX_CREATIONS = 200
MAX_JOB_HISTORY = 40

_data_dir: Path = PLUGIN_ROOT / ".data"
_ZHIENT_ENV_PATH = Path.home() / ".mcp-servers" / "zhient-image" / ".env"
_BEARER_TOKEN_RE = re.compile(r"\bsk-[A-Za-z0-9._-]{8,}\b")


def set_data_dir(path: str | Path) -> Path:
    global _data_dir
    resolved = Path(os.path.expanduser(str(path))).resolve()
    resolved.mkdir(parents=True, exist_ok=True)
    _data_dir = resolved
    return _data_dir


def get_data_dir() -> Path:
    _data_dir.mkdir(parents=True, exist_ok=True)
    return _data_dir


def settings_path() -> Path:
    return get_data_dir() / "settings.json"


def creations_path() -> Path:
    return get_data_dir() / "creations.json"


def jobs_history_path() -> Path:
    return get_data_dir() / "jobs.json"


def favorites_path() -> Path:
    return get_data_dir() / "favorites.json"


def atomic_write_json(path: Path, data: Any, *, secret: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        if secret:
            try:
                os.chmod(tmp_path, 0o600)
            except OSError:
                pass
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_path, path)
        if secret:
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def default_settings() -> dict[str, Any]:
    return {
        "base_url": "",
        "api_key": "",
        "default_model": "",
        "default_size": "auto",
        "default_out_dir": DEFAULT_OUT_DIR,
        "cached_models": [],
    }


def load_settings() -> dict[str, Any]:
    base = default_settings()
    p = settings_path()
    if p.exists():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                base.update(raw)
        except (OSError, json.JSONDecodeError):
            pass
    if not isinstance(base.get("cached_models"), list):
        base["cached_models"] = []
    else:
        base["cached_models"] = [str(m).strip() for m in base["cached_models"] if str(m).strip()]
    if str(base.get("default_size") or "") not in ALLOWED_SIZES:
        base["default_size"] = "auto"
    if not str(base.get("default_out_dir") or "").strip():
        base["default_out_dir"] = DEFAULT_OUT_DIR
    return base


def save_settings(data: dict[str, Any]) -> dict[str, Any]:
    merged = default_settings()
    merged.update(data)
    atomic_write_json(settings_path(), merged, secret=True)
    return merged


def update_settings(patch: dict[str, Any]) -> dict[str, Any]:
    current = load_settings()
    if patch.get("clear_api_key"):
        current["api_key"] = ""

    allowed_keys = {
        "base_url",
        "api_key",
        "default_model",
        "default_size",
        "default_out_dir",
        "cached_models",
    }
    for key, val in patch.items():
        if key not in allowed_keys or val is None:
            continue
        if key == "default_size":
            text = str(val).strip()
            if text not in ALLOWED_SIZES:
                raise ValueError(f"Unsupported size preset: {text}")
            current[key] = text
        elif key == "base_url":
            text = str(val).strip().rstrip("/")
            if text and not (text.startswith("http://") or text.startswith("https://")):
                raise ValueError("base_url must start with http:// or https://")
            current[key] = text
        elif key == "cached_models":
            if isinstance(val, list):
                current[key] = [str(m).strip() for m in val if str(m).strip()][:50]
        elif key == "api_key":
            text = str(val).strip()
            if text:
                current[key] = text
        elif key == "default_out_dir":
            text = str(val).strip() or DEFAULT_OUT_DIR
            current[key] = text
        else:
            current[key] = str(val).strip()
    return save_settings(current)


def _parse_dotenv_readonly(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    parsed: dict[str, str] = {}
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k:
                parsed[k] = v
    except OSError:
        return {}
    return parsed


def _mask_api_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 10:
        return "*" * len(key)
    return f"{key[:5]}...{key[-4:]}"


def redact_secret(text: str, api_key: str = "") -> str:
    out = str(text or "")
    if api_key and api_key in out:
        out = out.replace(api_key, "[REDACTED]")
    out = _BEARER_TOKEN_RE.sub("[REDACTED]", out)
    return out


def resolve_api_config(zhient_env_path: Path | None = None) -> dict[str, Any]:
    """Resolve effective API base_url, api_key, default_model, and output directory."""
    cfg = load_settings()
    env = os.environ
    zhient_env = _parse_dotenv_readonly(zhient_env_path or _ZHIENT_ENV_PATH)

    api_key = ""
    api_key_source = "none"
    if str(cfg.get("api_key") or "").strip():
        api_key = str(cfg["api_key"]).strip()
        api_key_source = "settings"
    else:
        for env_name in ("GPT_IMAGE_API_KEY", "OPENAI_API_KEY", "ZHIENT_API_KEY"):
            val = str(env.get(env_name) or "").strip()
            if val:
                api_key = val
                api_key_source = "env"
                break
        if not api_key and str(zhient_env.get("ZHIENT_API_KEY") or "").strip():
            api_key = str(zhient_env["ZHIENT_API_KEY"]).strip()
            api_key_source = "zhient_env"

    base_url = str(cfg.get("base_url") or "").strip().rstrip("/")
    if not base_url:
        for env_name in ("GPT_IMAGE_BASE_URL", "OPENAI_BASE_URL", "ZHIENT_BASE_URL"):
            val = str(env.get(env_name) or "").strip().rstrip("/")
            if val:
                base_url = val
                break
    if not base_url and str(zhient_env.get("ZHIENT_BASE_URL") or "").strip():
        base_url = str(zhient_env["ZHIENT_BASE_URL"]).strip().rstrip("/")
    if not base_url:
        base_url = DEFAULT_BASE_URL

    default_model = str(cfg.get("default_model") or "").strip()
    if not default_model:
        for env_name in ("GPT_IMAGE_DEFAULT_MODEL", "ZHIENT_DEFAULT_MODEL"):
            val = str(env.get(env_name) or "").strip()
            if val:
                default_model = val
                break
    if not default_model and str(zhient_env.get("ZHIENT_DEFAULT_MODEL") or "").strip():
        default_model = str(zhient_env["ZHIENT_DEFAULT_MODEL"]).strip()
    if not default_model:
        default_model = DEFAULT_MODEL

    out_dir = str(cfg.get("default_out_dir") or "").strip() or DEFAULT_OUT_DIR
    default_size = str(cfg.get("default_size") or "auto").strip()
    if default_size not in ALLOWED_SIZES:
        default_size = "auto"

    return {
        "base_url": base_url,
        "api_key": api_key,
        "default_model": default_model,
        "default_size": default_size,
        "default_out_dir": out_dir,
        "api_key_configured": bool(api_key),
        "api_key_masked": _mask_api_key(api_key),
        "api_key_source": api_key_source,
        "cached_models": list(cfg.get("cached_models") or []),
    }


def public_settings_summary(zhient_env_path: Path | None = None) -> dict[str, Any]:
    resolved = resolve_api_config(zhient_env_path=zhient_env_path)
    return {
        "base_url": resolved["base_url"],
        "default_model": resolved["default_model"],
        "default_size": resolved["default_size"],
        "default_out_dir": resolved["default_out_dir"],
        "api_key_configured": resolved["api_key_configured"],
        "api_key_masked": resolved["api_key_masked"],
        "api_key_source": resolved["api_key_source"],
        "cached_models": resolved["cached_models"],
    }


def load_creations() -> list[dict[str, Any]]:
    p = creations_path()
    if not p.exists():
        return []
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [r for r in raw if isinstance(r, dict)][:MAX_CREATIONS]
    except (OSError, json.JSONDecodeError):
        pass
    return []


def append_creation(entry: dict[str, Any]) -> list[dict[str, Any]]:
    rows = [r for r in load_creations() if r.get("id") != entry.get("id")]
    rows.insert(0, entry)
    rows = rows[:MAX_CREATIONS]
    atomic_write_json(creations_path(), rows)
    return rows


def delete_creation(creation_id: str, *, delete_file: bool = False) -> tuple[bool, list[dict[str, Any]]]:
    cid = (creation_id or "").strip()
    rows = load_creations()
    target = next((r for r in rows if str(r.get("id") or "") == cid), None)
    if not target:
        return False, rows
    remaining = [r for r in rows if str(r.get("id") or "") != cid]
    atomic_write_json(creations_path(), remaining)
    if delete_file:
        lp = str(target.get("local_path") or "").strip()
        if lp:
            try:
                p = Path(lp).resolve()
                out_dir = Path(os.path.expanduser(resolve_api_config()["default_out_dir"])).resolve()
                if p.is_file() and (out_dir in p.parents or p.parent == out_dir):
                    p.unlink()
            except OSError:
                pass
    return True, remaining


def load_job_history() -> list[dict[str, Any]]:
    p = jobs_history_path()
    if not p.exists():
        return []
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [row for row in raw if isinstance(row, dict)][:MAX_JOB_HISTORY]
    except (OSError, json.JSONDecodeError):
        pass
    return []


def append_job_history(entry: dict[str, Any]) -> list[dict[str, Any]]:
    rows = [r for r in load_job_history() if r.get("id") != entry.get("id")]
    rows.insert(0, entry)
    rows = rows[:MAX_JOB_HISTORY]
    atomic_write_json(jobs_history_path(), rows)
    return rows


def load_favorites() -> dict[str, list[str]]:
    p = favorites_path()
    empty: dict[str, list[str]] = {"cases": [], "creations": []}
    if not p.exists():
        return empty
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return {
                "cases": [str(x) for x in (raw.get("cases") or []) if str(x).strip()],
                "creations": [str(x) for x in (raw.get("creations") or []) if str(x).strip()],
            }
    except (OSError, json.JSONDecodeError):
        pass
    return empty


def toggle_favorite(target_type: str, target_id: str) -> tuple[bool, dict[str, list[str]]]:
    key = "cases" if target_type == "case" else "creations"
    tid = str(target_id or "").strip()
    if not tid:
        raise ValueError("target_id cannot be empty")
    favs = load_favorites()
    bucket = favs[key]
    if tid in bucket:
        favs[key] = [x for x in bucket if x != tid]
        added = False
    else:
        favs[key] = [tid, *bucket]
        added = True
    atomic_write_json(favorites_path(), favs)
    return added, favs
