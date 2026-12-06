"""Concise model-facing plain-text formatters for GPT Image Studio."""

from __future__ import annotations

from typing import Any


def format_overview_text(state: dict[str, Any]) -> str:
    cfg = state.get("settings") or {}
    meta = state.get("showcase_meta") or {}
    creations = state.get("creations") or []
    jobs = state.get("jobs") or []
    running = sum(1 for j in jobs if j.get("status") == "running")

    lines = [
        "GPT Image 画布 (GPT Image Studio)",
        f"- API 端点: {cfg.get('base_url') or '未配置'} (密钥: {'已配置' if cfg.get('api_key_configured') else '未配置'})",
        f"- 默认模型: {cfg.get('default_model') or 'gpt-image-2.6-flare'} | 默认尺寸: {cfg.get('default_size') or 'auto'}",
        f"- 灵感广场: {meta.get('total_cases', 0)} 条开源提示词案例 · {len(meta.get('categories') or [])} 个分类",
        f"- 本地作品: {len(creations)} 张 | 进行中任务: {running}",
    ]
    return "\n".join(lines)


def format_job_text(job: dict[str, Any]) -> str:
    jid = job.get("id") or "?"
    status = job.get("status") or "unknown"
    kind = "编辑图片" if job.get("kind") == "edit" else "生成图片"
    done = job.get("completed_count", 0)
    total = job.get("count", 1)
    model = job.get("model") or ""
    paths = job.get("output_paths") or []
    parts = [f"[{jid}] {kind} ({status}) · {done}/{total} 张 · {model}"]
    if paths:
        parts.append("输出文件:\n" + "\n".join(f"  - {p}" for p in paths))
    if job.get("error"):
        parts.append(f"提示/错误: {job['error']}")
    return "\n".join(parts)


def format_showcase_text(res: dict[str, Any]) -> str:
    items = res.get("items") or []
    total = res.get("total", len(items))
    lines = [f"灵感广场匹配 {total} 条案例（本页 {len(items)} 条）："]
    for item in items[:10]:
        ref_tag = " [需参考图]" if item.get("needs_ref") else ""
        lines.append(
            f"- #{item.get('id')} [{item.get('category_cn') or item.get('category')}] {item.get('title')}{ref_tag}: {item.get('prompt_preview')}"
        )
    if len(items) > 10:
        lines.append(f"… 其余 {len(items) - 10} 条可在 structuredContent 中查看")
    return "\n".join(lines)
