#!/usr/bin/env python3
"""Cross-platform installer for GPT Image 画布 (Antigravity Plugin).

Works on macOS, Windows, and Linux using only the Python standard library.
Usage:
    python3 scripts/install.py
"""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGINS_DIR = Path.home() / ".gemini" / "config" / "plugins"
TARGET_PLUGIN_DIR = PLUGINS_DIR / "gpt-image"


def _ensure_plugin_link() -> Path:
    PLUGINS_DIR.mkdir(parents=True, exist_ok=True)
    if REPO_ROOT.resolve() == TARGET_PLUGIN_DIR.resolve():
        print(f"[ok] Plugin already located at {TARGET_PLUGIN_DIR}")
        return TARGET_PLUGIN_DIR

    if TARGET_PLUGIN_DIR.is_symlink():
        if TARGET_PLUGIN_DIR.resolve() == REPO_ROOT.resolve():
            print(f"[ok] Symlink already active: {TARGET_PLUGIN_DIR} -> {REPO_ROOT}")
            return TARGET_PLUGIN_DIR
        TARGET_PLUGIN_DIR.unlink()
    elif TARGET_PLUGIN_DIR.exists():
        print(f"[warn] {TARGET_PLUGIN_DIR} already exists (not a symlink). Using existing location.")
        return TARGET_PLUGIN_DIR

    system = platform.system()
    if system == "Windows":
        try:
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(TARGET_PLUGIN_DIR), str(REPO_ROOT)],
                check=True,
                capture_output=True,
            )
            print(f"[ok] Created Windows junction: {TARGET_PLUGIN_DIR} -> {REPO_ROOT}")
            return TARGET_PLUGIN_DIR
        except Exception:
            shutil.copytree(REPO_ROOT, TARGET_PLUGIN_DIR, ignore=shutil.ignore_patterns(".git", ".venv", "node_modules"))
            print(f"[ok] Copied plugin into {TARGET_PLUGIN_DIR}")
            return TARGET_PLUGIN_DIR

    TARGET_PLUGIN_DIR.symlink_to(REPO_ROOT)
    print(f"[ok] Linked plugin: {TARGET_PLUGIN_DIR} -> {REPO_ROOT}")
    return TARGET_PLUGIN_DIR


def _find_uv() -> str:
    uv_bin = shutil.which("uv")
    if uv_bin:
        return uv_bin
    for fallback in (
        Path.home() / ".local" / "bin" / "uv",
        Path.home() / ".cargo" / "bin" / "uv",
        Path.home() / ".local" / "bin" / "uv.exe",
    ):
        if fallback.is_file():
            return str(fallback)
    print(
        "[error] 'uv' is not installed. Install it first:\n"
        "  macOS/Linux: curl -LsSf https://astral.sh/uv/install.sh | sh\n"
        "  Windows:     powershell -ExecutionPolicy ByPass -c \"irm https://astral.sh/uv/install.ps1 | iex\"",
        file=sys.stderr,
    )
    sys.exit(1)


def _sync_python_env(plugin_dir: Path) -> None:
    uv_bin = _find_uv()
    server_dir = plugin_dir / "server"
    print(f"[run] {uv_bin} --directory {server_dir} sync")
    subprocess.run([uv_bin, "--directory", str(server_dir), "sync"], check=True)
    print("[ok] Python MCP server environment ready.")


def main() -> None:
    plugin_dir = _ensure_plugin_link()
    _sync_python_env(plugin_dir)

    studio_bundle = plugin_dir / "ui" / "dist" / "studio.html"
    if not studio_bundle.is_file():
        print(f"[warn] Missing UI bundle at {studio_bundle}. Run: cd ui && npm install && npm run build")
    else:
        print(f"[ok] UI bundle ready: {studio_bundle} ({studio_bundle.stat().st_size} bytes)")

    showcase_file = plugin_dir / "data" / "showcase_cases.json"
    if not showcase_file.is_file():
        print(f"[warn] Missing showcase catalog at {showcase_file}. Run: python3 scripts/sync_showcase.py")
    else:
        print(f"[ok] Showcase catalog ready: {showcase_file} ({showcase_file.stat().st_size} bytes)")

    print("\n=== GPT Image 画布插件安装完成 ===")
    print(f"1. Antigravity 插件路径：{plugin_dir}")
    print("2. 在 Antigravity 侧边栏或对话中打开「GPT Image 画布」即可使用。")
    print("3. 如需更换端点或 API Key，点击画布右上角「设置」即可配置（支持环境变量、本机 .env 自动检测或面板内手动填写）。")


if __name__ == "__main__":
    main()
