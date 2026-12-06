"""Showcase prompt catalog loader, category indexer, search engine, and GitHub sync."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any, Iterable

import httpx

from settings import PLUGIN_ROOT, get_data_dir

_SYNC_SCRIPT = PLUGIN_ROOT / "scripts" / "sync_showcase.py"
_spec = importlib.util.spec_from_file_location("_sync_showcase", str(_SYNC_SCRIPT))
if _spec is None or _spec.loader is None:  # pragma: no cover
    raise RuntimeError(f"Unable to load sync_showcase module from {_SYNC_SCRIPT}")
_sync_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sync_mod)

SOURCE_CASES_URL: str = _sync_mod.SOURCE_CASES_URL
CATEGORY_LABELS_CN: dict[str, str] = _sync_mod.CATEGORY_LABELS_CN
normalize_showcase_payload = _sync_mod.normalize_showcase_payload
atomic_write_json = _sync_mod.atomic_write_json

_cache_key: tuple[Path, int] | None = None
_cache_data: dict[str, Any] | None = None


def _active_catalog_path() -> Path:
    data_catalog = get_data_dir() / "showcase_cases.json"
    bundled_catalog = PLUGIN_ROOT / "data" / "showcase_cases.json"
    if data_catalog.is_file():
        if not bundled_catalog.is_file():
            return data_catalog
        try:
            if data_catalog.stat().st_mtime_ns >= bundled_catalog.stat().st_mtime_ns:
                return data_catalog
        except OSError:
            return data_catalog
    return bundled_catalog


def load_showcase_catalog(force: bool = False) -> dict[str, Any]:
    """Load showcase_cases.json with mtime-based in-memory caching."""
    global _cache_key, _cache_data
    path = _active_catalog_path()
    if not path.is_file():
        return {
            "source_repo": _sync_mod.SOURCE_REPO,
            "license": _sync_mod.SOURCE_LICENSE,
            "synced_at": "",
            "total_cases": 0,
            "categories": [],
            "cases": [],
        }
    mtime_ns = path.stat().st_mtime_ns
    key = (path, mtime_ns)
    if not force and _cache_data is not None and _cache_key == key:
        return _cache_data

    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raw = {"cases": []}
    _cache_key = key
    _cache_data = raw
    return raw


def get_showcase_meta() -> dict[str, Any]:
    cat = load_showcase_catalog()
    cases: list[dict[str, Any]] = cat.get("cases") or []
    featured_count = sum(1 for c in cases if c.get("featured"))
    edit_count = sum(1 for c in cases if c.get("needs_ref"))
    return {
        "source_repo": cat.get("source_repo") or _sync_mod.SOURCE_REPO,
        "license": cat.get("license") or _sync_mod.SOURCE_LICENSE,
        "synced_at": cat.get("synced_at") or "",
        "total_cases": len(cases),
        "featured_count": featured_count,
        "edit_count": edit_count,
        "categories": list(cat.get("categories") or []),
    }


def get_categories_summary() -> list[dict[str, Any]]:
    return get_showcase_meta()["categories"]


def get_showcase_case(case_id: int) -> dict[str, Any] | None:
    cat = load_showcase_catalog()
    for row in cat.get("cases") or []:
        if int(row.get("id") or 0) == int(case_id):
            return dict(row)
    return None


def query_showcase(
    *,
    category: str = "all",
    search: str = "",
    featured_only: bool = False,
    edit_only: bool = False,
    favorites_only: bool = False,
    favorite_ids: Iterable[str] | None = None,
    offset: int = 0,
    limit: int = 24,
) -> dict[str, Any]:
    """Filter and paginate showcase prompt cases."""
    cat = load_showcase_catalog()
    cases: list[dict[str, Any]] = cat.get("cases") or []
    cat_filter = (category or "all").strip()
    fav_set = {str(x) for x in (favorite_ids or [])}
    tokens = [tok for tok in (search or "").strip().lower().split() if tok]

    matched: list[dict[str, Any]] = []
    for row in cases:
        if cat_filter and cat_filter.lower() != "all":
            if row.get("category") != cat_filter and row.get("category_cn") != cat_filter:
                continue
        if featured_only and not row.get("featured"):
            continue
        if edit_only and not row.get("needs_ref"):
            continue
        if favorites_only and str(row.get("id")) not in fav_set:
            continue
        if tokens:
            haystack = " ".join(
                [
                    str(row.get("id") or ""),
                    str(row.get("title") or ""),
                    str(row.get("prompt") or ""),
                    str(row.get("category") or ""),
                    str(row.get("category_cn") or ""),
                    " ".join(row.get("styles") or []),
                    " ".join(row.get("scenes") or []),
                    str(row.get("source_label") or ""),
                ]
            ).lower()
            if not all(tok in haystack for tok in tokens):
                continue
        matched.append(row)

    safe_offset = max(0, int(offset))
    safe_limit = max(1, min(int(limit), 100))
    page = matched[safe_offset : safe_offset + safe_limit]

    return {
        "ok": True,
        "total": len(matched),
        "offset": safe_offset,
        "limit": safe_limit,
        "has_more": safe_offset + len(page) < len(matched),
        "source_repo": cat.get("source_repo") or _sync_mod.SOURCE_REPO,
        "license": cat.get("license") or _sync_mod.SOURCE_LICENSE,
        "synced_at": cat.get("synced_at") or "",
        "items": page,
    }


async def sync_showcase_from_github(dest_path: Path | None = None, timeout: float = 30.0) -> dict[str, Any]:
    """Fetch latest cases.json from GitHub and persist normalized catalog."""
    target = dest_path or (get_data_dir() / "showcase_cases.json")
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(SOURCE_CASES_URL, headers={"User-Agent": "agr-image-studio/0.1"})
        resp.raise_for_status()
        raw_data = resp.json()
    payload = normalize_showcase_payload(raw_data)
    atomic_write_json(target, payload)
    load_showcase_catalog(force=True)
    return {
        "ok": True,
        "path": str(target),
        "total_cases": payload["total_cases"],
        "categories_count": len(payload["categories"]),
        "synced_at": payload["synced_at"],
    }
