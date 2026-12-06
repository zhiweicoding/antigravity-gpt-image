<div align="center">

<img src="assets/logo.svg" alt="GPT Image Canvas Logo" width="88" height="88" />

# GPT Image Canvas (`antigravity-gpt-image`)

**An interactive visual canvas & MCP App plugin for Antigravity — Text-to-Image, Multi-Reference Image Editing, and a 546+ Categorized Open-Source Prompt Showcase with 1-Click Replication.**

**English** | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Windows%20%7C%20Linux-0ea5e9.svg)](#manual-installation)
[![MCP App](https://img.shields.io/badge/Antigravity-MCP%20App-6366f1.svg)](#how-to-launch-in-antigravity)
[![Prompt Library](https://img.shields.io/badge/Prompt%20Showcase-546%2B%20Cases%20(13%20Categories)-f59e0b.svg)](#prompt-showcase--one-click-replication)

</div>

---

![GPT Image Canvas Dark Studio Preview](assets/preview-dark.png)

<details>
<summary>View Light Gallery Theme Preview</summary>

![GPT Image Canvas Light Gallery Preview](assets/preview-light.png)

</details>

---

## 🤖 One-Line AI Auto-Install (Recommended)

Copy and send this prompt directly to **Antigravity** (or Claude Code / Codex CLI), and your assistant will clone the repository, install dependencies, link the plugin, and confirm when the canvas is ready:

```text
Please install GPT Image Canvas from https://github.com/zhiweicoding/antigravity-gpt-image:
1. Clone the repository to ~/.gemini/config/plugins/gpt-image (on Windows, clone to %USERPROFILE%\.gemini\config\plugins\gpt-image).
2. Run python3 scripts/install.py inside that directory to set up the Python uv environment and verify the UI bundle and showcase catalog.
3. Tell me how to reload/restart Antigravity and launch "GPT Image 画布" from the sidebar, side pane "+" menu, or chat.
```

---

## ✨ Key Features

- **Top-Center Hero Composer (Text-to-Image & Multi-Ref Image Editing)**
  - **Text-to-Image (`文生图`)**: Write prompts in a clean, distraction-free studio box with instant selectors for model, aspect ratio/size (`auto`, `1:1`, `3:2`, `2:3`, `16:9`, `9:16`), and batch count (`1–4` parallel generations). Submit effortlessly with `⌘+Enter` / `Ctrl+Enter`.
  - **Image Editing (`编辑图片`)**: Attach up to **8 reference images** via file picker, drag-and-drop, `⌘V` / `Ctrl+V` clipboard paste, from **My Creations**, or straight from any showcase example.
- **Categorized Community Prompt Showcase (`546+` Cases across `13` Categories)**
  - Bundled with **546 curated GPT Image 2 / 2.5 cases** from the MIT-licensed [`freestylefly/awesome-gpt-image-2`](https://github.com/freestylefly/awesome-gpt-image-2) repository.
  - Browse across **13 categories** (Posters & Typography, Photography & Realism, UI & Interfaces, Illustration & Art, Charts & Infographics, Products & E-commerce, Characters & People, Brand & Logos, Scenes & Storytelling, History & Classical Themes, Architecture & Spaces, Documents & Publishing, Other Use Cases) with multi-keyword search plus **Featured** and **Image-to-Image** filters.
  - **One-Click Replication & Remixing**: Hover or click any card to inspect the full prompt, click **Replicate Prompt** (auto-fills prompt, suggested aspect ratio, and edit-mode reference hint), or click **Edit with Image** to stage the showcase artwork directly as your reference image.
- **OpenAI-Compatible API Support & Resilient Processing**
  - Works seamlessly with the official **OpenAI** API (`https://api.openai.com/v1`), OpenRouter, or any OpenAI-compatible `/v1/images/generations` and `/v1/images/edits` gateway (`gpt-image-2.6-flare`, `gpt-image-2.6-sunburst`, `gpt-image-2.6`, `gpt-image-2.5-*`, `gpt-image-2`, `gpt-image-1.5`, `gpt-image-1`).
  - Automatic size/multipart field fallback (`image[]` → `image`) and high-quality Lanczos aspect-ratio cropping (`16:9` → `1920×1080`, `9:16` → `1080×1920`).
- **Resilient Gallery, Favorites & Adaptive Themes**
  - 3-tier showcase image loading (`jsDelivr CDN` → `GitHub Raw` → local backend thumbnail cache) so previews remain fast and reliable even on restricted networks.
  - Live progress cards, recent creations strip, full-resolution lightbox, favorites bookmarking, and **Light Gallery / Dark Studio** themes that follow your Antigravity host theme automatically.

---

## 📦 Manual Installation

### Prerequisites

- **[uv](https://docs.astral.sh/uv/)** (manages the isolated Python 3.12+ MCP Server environment automatically)
- **Antigravity** (Desktop or CLI)
- An OpenAI or OpenAI-compatible image generation API key (optional on install — configurable anytime inside the UI)

### Install Steps

**macOS / Linux:**

```bash
git clone https://github.com/zhiweicoding/antigravity-gpt-image.git ~/.gemini/config/plugins/gpt-image
python3 ~/.gemini/config/plugins/gpt-image/scripts/install.py
```

**Windows (PowerShell):**

```powershell
git clone https://github.com/zhiweicoding/antigravity-gpt-image.git "$HOME\.gemini\config\plugins\gpt-image"
python "$HOME\.gemini\config\plugins\gpt-image\scripts\install.py"
```

> `scripts/install.py` links the plugin directory, syncs the Python `uv` environment in `server/`, and verifies the pre-built single-file UI (`ui/dist/studio.html`) and showcase dataset (`data/showcase_cases.json`). Ordinary users do **not** need Node.js installed.

---

## 🚀 How to Launch in Antigravity

After installing, refresh MCP servers or restart Antigravity once, then open **GPT Image 画布** using any of these three entrypoints:

1. **Left Sidebar (Global View)**: Click the **GPT Image 画布** icon in Antigravity's left sidebar for a full-screen studio canvas.
2. **Side Pane (`+` Menu)**: Click **`+`** in the side pane header and select **GPT Image 画布**.
3. **Chat Prompt**: Ask Antigravity directly:
   - `"Open GPT Image 画布"` / `"打开 GPT Image 画布"`
   - `"Search poster prompts in GPT Image 画布"`

---

## 🔐 API Configuration & Security

API credentials are resolved in the following order (most specific first):

1. **Studio Settings Drawer** (top-right gear icon → saved to `${PLUGIN_DATA}/settings.json` with restrictive `0600` file permissions).
2. **Environment Variables**:
   - Key: `GPT_IMAGE_API_KEY`, `OPENAI_API_KEY`, or `ZHIENT_API_KEY`
   - Base URL: `GPT_IMAGE_BASE_URL`, `OPENAI_BASE_URL`, or `ZHIENT_BASE_URL`
   - Default Model: `GPT_IMAGE_DEFAULT_MODEL` or `ZHIENT_DEFAULT_MODEL`
3. **Local `.env` Auto-Discovery** (optional read-only fallback if present on your machine).
4. **Default Fallback**: `https://api.openai.com/v1` with `gpt-image-2.6-flare`.

> **Security Guarantees**: Raw API keys are **never** exposed to the model context or UI state (only masked indicators like `sk-pr...89ab` are shown), and error logs/responses automatically redact bearer tokens.

---

## 🎯 Supported Models & Aspect Presets

| Category | Options | Notes |
| :--- | :--- | :--- |
| **Models** | `gpt-image-2.6-flare`, `gpt-image-2.6-sunburst`, `gpt-image-2.6`, `gpt-image-2.5-flare`, `gpt-image-2.5-sunburst`, `gpt-image-2`, `gpt-image-1.5`, `gpt-image-1` | Dynamically synced from your endpoint's `/v1/models` with static fallback |
| **Aspect / Size** | `auto`, `1024x1024` (`1:1`), `1536x1024` (`3:2`), `1024x1536` (`2:3`), `16:9` (`1920×1080`), `9:16` (`1080×1920`) | `16:9` and `9:16` apply head-preserving Lanczos aspect crop & resize |
| **Editing Refs** | Up to `8` local images per edit job | Supports click picker, drag-and-drop, `⌘V`/`Ctrl+V`, Creations, or Showcase images |
| **Batch Count** | `1`, `2`, or `4` images per run | Concurrent async execution with live per-image progress |

---

## 🏗️ Architecture

```mermaid
flowchart LR
    A["Antigravity Host & Chat Agent"] <-->|"MCP stdio"| B["server/server.py (Python + MCPServer)"]
    B <-->|"JSON-RPC postMessage"| C["ui/dist/studio.html (Single-File MCP App)"]
    B -->|"HTTPS OpenAI Protocol"| D["/v1/images/generations & /v1/images/edits"]
    B -->|"Catalog & Cache"| E["data/showcase_cases.json & ${PLUGIN_DATA}"]
```

---

## 🛠️ Local Development & Testing

```bash
# Refresh the curated showcase dataset from GitHub (MIT)
python3 scripts/sync_showcase.py

# Typecheck and rebuild the single-file MCP App frontend (requires Node.js 18+)
cd ui && npm install && npm run typecheck && npm run build

# Run backend unit & integration tests
cd server && uv sync --extra dev && uv run pytest -v
```

---

## 🧩 Companion Antigravity Plugin

Looking for **Google Flow (Veo 3.1 / Omni 1.2 / Nano Banana)** video and image generation directly inside Antigravity? Check out the companion plugin:

- **[antigravity-gflow — Google Flow Studio](https://github.com/zhiweicoding/antigravity-gflow)**: Silent Chrome MV3 background-tab automation + visual gallery workbench for Google Flow.

---

## 🙏 Credits & License

- **Plugin Code**: Licensed under the [MIT License](LICENSE).
- **Prompt Showcase Dataset**: Curated prompts and showcase examples are sourced from [`freestylefly/awesome-gpt-image-2`](https://github.com/freestylefly/awesome-gpt-image-2) (MIT License).
