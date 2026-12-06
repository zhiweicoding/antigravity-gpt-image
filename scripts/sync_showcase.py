#!/usr/bin/env python3
"""Sync curated GPT Image prompt cases from freestylefly/awesome-gpt-image-2 (MIT).

Uses only the Python standard library so it can run standalone or be imported by the MCP server.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SOURCE_REPO = "https://github.com/freestylefly/awesome-gpt-image-2"
SOURCE_LICENSE = "MIT"
SOURCE_CASES_URL = "https://raw.githubusercontent.com/freestylefly/awesome-gpt-image-2/main/data/cases.json"
CDN_IMAGE_BASE = "https://cdn.jsdelivr.net/gh/freestylefly/awesome-gpt-image-2@main/data/images"
RAW_IMAGE_BASE = "https://raw.githubusercontent.com/freestylefly/awesome-gpt-image-2/main/data/images"

CATEGORY_LABELS_CN: dict[str, str] = {
    "Posters & Typography": "海报字体",
    "Photography & Realism": "摄影写实",
    "UI & Interfaces": "UI 界面",
    "Illustration & Art": "插画艺术",
    "Charts & Infographics": "信息图表",
    "Products & E-commerce": "电商产品",
    "Characters & People": "角色人物",
    "Brand & Logos": "品牌 Logo",
    "Scenes & Storytelling": "场景叙事",
    "History & Classical Themes": "历史古典",
    "Architecture & Spaces": "建筑空间",
    "Documents & Publishing": "文档出版",
    "Other Use Cases": "创意玩法",
}

_REF_HINT_RE = re.compile(
    r"(?:"
    r"(?:uploaded|input|reference|provided|attached|original|source|given)\s+(?:photo|image|portrait|picture|selfie|face|product)|"
    r"(?:transform|convert|turn|recreate|reimagine|edit)\s+(?:the|this)\s+(?:photo|image|portrait|picture|input)|"
    r"based\s+on\s+(?:the|this)\s+(?:photo|image|portrait|picture|reference)|"
    r"provided\s+reference|"
    r"from\s+the\s+reference|"
    r"use\s+the\s+attached|"
    r"use\s+my\s+uploaded|"
    r"the\s+person\s+in\s+(?:the|this)\s+photo|"
    r"keep\s+the\s+(?:subject|person|face|identity)\s+from|"
    r"\bREFERENCE_\d+\b|"
    r"this\s+photo\b|"
    r"基于上传|上传.{0,8}(?:照片|图片|人像|原图)|"
    r"将图中|把图中|根据参考图|参考图中的"
    r")",
    re.IGNORECASE,
)

_PORTRAIT_RE = re.compile(
    r"\b(?:vertical|portrait|9:16|2:3|3:4|poster|phone\s+screen|mobile\s+screen|book\s+cover|magazine\s+cover)\b|竖屏|竖版|海报",
    re.IGNORECASE,
)
_LANDSCAPE_RE = re.compile(
    r"\b(?:horizontal|landscape|16:9|3:2|widescreen|wide\s+shot|banner|cinematic\s+wide|desktop\s+ui)\b|横屏|横版|宽屏",
    re.IGNORECASE,
)
_SQUARE_RE = re.compile(
    r"\b(?:square|1:1|avatar|app\s+icon|profile\s+icon|album\s+cover|sticker\s+sheet)\b|正方形|方图",
    re.IGNORECASE,
)


def detect_needs_ref(prompt: str) -> bool:
    """Return True when a prompt expects a user-supplied reference photo/image."""
    return bool(_REF_HINT_RE.search(prompt or ""))


def infer_suggested_size(prompt: str) -> str:
    """Infer an OpenAI GPT Image size preset from prompt framing hints."""
    text = prompt or ""
    if _PORTRAIT_RE.search(text):
        return "1024x1536"
    if _LANDSCAPE_RE.search(text):
        return "1536x1024"
    if _SQUARE_RE.search(text):
        return "1024x1024"
    return "auto"


def _make_preview(prompt: str, limit: int = 180) -> str:
    compact = re.sub(r"\s+", " ", (prompt or "").strip())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "…"


def atomic_write_json(path: Path, payload: Any) -> None:
    """Write JSON atomically using a sibling temporary file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_path, path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def normalize_showcase_payload(raw_data: dict[str, Any]) -> dict[str, Any]:
    """Normalize upstream cases.json into the GPT Image Canvas catalog schema."""
    raw_cases = raw_data.get("cases") or []
    normalized: list[dict[str, Any]] = []
    cat_counts: dict[str, int] = {}

    for row in raw_cases:
        if not isinstance(row, dict):
            continue
        prompt = str(row.get("prompt") or "").strip()
        raw_img = str(row.get("image") or "").strip()
        if not prompt or not raw_img:
            continue

        image_file = raw_img.split("/")[-1].strip()
        if not image_file:
            continue

        try:
            case_id = int(row.get("id") or 0)
        except (TypeError, ValueError):
            case_id = 0

        category = str(row.get("category") or "Other Use Cases").strip() or "Other Use Cases"
        category_cn = CATEGORY_LABELS_CN.get(category, category)
        featured = bool(row.get("featured"))
        needs_ref = detect_needs_ref(prompt)
        suggested_size = infer_suggested_size(prompt)
        styles = [str(s).strip() for s in (row.get("styles") or []) if str(s).strip()]
        scenes = [str(s).strip() for s in (row.get("scenes") or []) if str(s).strip()]
        preview_src = str(row.get("promptPreview") or "").strip()
        prompt_preview = _make_preview(preview_src or prompt, limit=180)

        cat_counts[category] = cat_counts.get(category, 0) + 1

        normalized.append(
            {
                "id": case_id,
                "title": str(row.get("title") or f"案例 #{case_id}").strip(),
                "category": category,
                "category_cn": category_cn,
                "styles": styles,
                "scenes": scenes,
                "featured": featured,
                "needs_ref": needs_ref,
                "suggested_size": suggested_size,
                "prompt": prompt,
                "prompt_preview": prompt_preview,
                "image_file": image_file,
                "image_url": f"{CDN_IMAGE_BASE}/{image_file}",
                "image_fallback_url": f"{RAW_IMAGE_BASE}/{image_file}",
                "source_label": str(row.get("sourceLabel") or "").strip(),
                "source_url": str(row.get("sourceUrl") or "").strip(),
                "github_url": str(row.get("githubUrl") or "").strip(),
            }
        )

    normalized.sort(key=lambda item: (-int(bool(item["featured"])), -int(item["id"])))

    categories = [
        {
            "id": cat_id,
            "label_cn": CATEGORY_LABELS_CN.get(cat_id, cat_id),
            "count": count,
        }
        for cat_id, count in sorted(cat_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    return {
        "source_repo": SOURCE_REPO,
        "license": SOURCE_LICENSE,
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "total_cases": len(normalized),
        "categories": categories,
        "cases": normalized,
    }


def fetch_and_write_showcase(dest_path: Path, timeout: float = 30.0) -> dict[str, Any]:
    """Download upstream cases.json and write normalized catalog to dest_path."""
    req = urllib.request.Request(SOURCE_CASES_URL, headers={"User-Agent": "agr-image-sync/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw_data = json.loads(resp.read().decode("utf-8"))
    payload = normalize_showcase_payload(raw_data)
    atomic_write_json(dest_path, payload)
    return payload


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    dest = repo_root / "data" / "showcase_cases.json"
    payload = fetch_and_write_showcase(dest)
    print(
        f"[ok] Synced {payload['total_cases']} cases across {len(payload['categories'])} categories -> {dest}"
    )


if __name__ == "__main__":
    main()
