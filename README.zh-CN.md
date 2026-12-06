<div align="center">

<img src="assets/logo.svg" alt="GPT Image 画布 Logo" width="88" height="88" />

# GPT Image 画布 (`antigravity-gpt-image`)

**专为 Antigravity 打造的交互式 AI 图像创作画布（MCP App）—— 集「文生图 / 多图编辑」、本地作品管理与「546+ 分类开源提示词灵感广场」于一体，看到喜欢的作品点击即可一键复刻。**

[English](README.md) | **简体中文** | [日本語](README.ja.md) | [한국어](README.ko.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Windows%20%7C%20Linux-0ea5e9.svg)](#手动安装)
[![MCP App](https://img.shields.io/badge/Antigravity-MCP%20App-6366f1.svg)](#在-antigravity-中启动)
[![Prompt Library](https://img.shields.io/badge/Prompt%20Showcase-546%2B%20精选案例%20(13%20分类)-f59e0b.svg)](#核心特性)

</div>

---

![GPT Image 画布深色模式预览](assets/preview-dark.png)

<details>
<summary>查看浅色画廊模式界面预览</summary>

![GPT Image 画布浅色模式预览](assets/preview-light.png)

</details>

---

## 🤖 一句话交给 AI 全自动安装（推荐）

把下面这段话直接发送给 **Antigravity**（或 Claude Code / Codex CLI 等带终端能力的 AI 助手），它会自动帮你克隆仓库、配置 Python 环境、安装插件并引导启动：

```text
请帮我安装 GPT Image 画布（https://github.com/zhiweicoding/antigravity-gpt-image）：
1. 把仓库克隆到 ~/.gemini/config/plugins/gpt-image（Windows 克隆到 %USERPROFILE%\.gemini\config\plugins\gpt-image）；
2. 运行该目录下的 python3 scripts/install.py 完成 uv 依赖同步并校验前端产物与案例库；
3. 告诉我如何刷新或重启 Antigravity，以及如何从侧边栏、侧边面板「+」菜单或对话打开「GPT Image 画布」。
```

---

## ✨ 核心特性

- **顶部居中全能创作台（文生图 + 多图编辑）**
  - **文生图模式**：在居中简洁的创作框中输入描述，自由切换模型、画幅尺寸（`自动` / `1:1` / `3:2` / `2:3` / `16:9` / `9:16`）与并发张数（`1–4` 张），支持 `⌘+Enter` / `Ctrl+Enter` 极速提交。
  - **编辑图片模式**：支持最多 **8 张参考图**，可通过本地文件选择、拖拽图片、`⌘V` / `Ctrl+V` 剪贴板粘贴、从「我的作品」挑图，或直接引用灵感广场图片进行二次编辑。
- **分类开源提示词灵感广场（546+ 案例 / 13 个中文分类）**
  - 内置源自 MIT 开源项目 [`freestylefly/awesome-gpt-image-2`](https://github.com/freestylefly/awesome-gpt-image-2) 的 **546 条精选 GPT Image 2 / 2.5 提示词案例与效果图**。
  - 覆盖 **13 个精选分类**（海报字体、摄影写实、UI 界面、插画艺术、信息图表、电商产品、角色人物、品牌 Logo、场景叙事、历史古典、建筑空间、文档出版、创意玩法），支持多关键词搜索，以及 **精选推荐** 与 **图生图模板** 快捷筛选。
  - **一键复刻 & 以图二创**：悬停或点击任意案例即可查看完整提示词；点 **复刻提示词** 自动填充提示词、建议画幅及参考图提醒；点 **以此图编辑** 直接把案例图设为参考图开始重绘。
- **全面兼容 OpenAI 图像协议**
  - 完美支持 OpenAI 官方接口（`https://api.openai.com/v1`）、OpenRouter 或任意兼容 `/v1/images/generations`、`/v1/images/edits` 的服务端点（支持 `gpt-image-2.6-flare`、`gpt-image-2.6-sunburst`、`gpt-image-2.6`、`gpt-image-2.5-*`、`gpt-image-2`、`gpt-image-1.5`、`gpt-image-1`）。
  - 内置 `image[]` / `image` 多格式及尺寸回退策略，针对 `16:9`（`1920×1080`）和 `9:16`（`1080×1920`）自动执行人像友好比例裁切与 Lanczos 高清缩放。
- **三级图片加载兜底 & 自适应明暗双主题**
  - 案例缩略图采用 `jsDelivr CDN → GitHub Raw → 后端本地缓存` 三级加载策略，弱网环境下也能稳定显示；支持「我的作品」「已收藏」管理及跟随 Antigravity 宿主主题的深浅色无缝切换。

---

## 📦 手动安装

### 前置条件

- **[uv](https://docs.astral.sh/uv/)**（用于隔离运行 Python 3.12+ MCP Server）
- **Antigravity**（桌面端或 CLI）
- OpenAI 或兼容协议的图像生成 API Key（安装时无需预先填写，装好后在画布右上角随时配置）

### 安装命令

**macOS / Linux：**

```bash
git clone https://github.com/zhiweicoding/antigravity-gpt-image.git ~/.gemini/config/plugins/gpt-image
python3 ~/.gemini/config/plugins/gpt-image/scripts/install.py
```

**Windows（PowerShell）：**

```powershell
git clone https://github.com/zhiweicoding/antigravity-gpt-image.git "$HOME\.gemini\config\plugins\gpt-image"
python "$HOME\.gemini\config\plugins\gpt-image\scripts\install.py"
```

> `scripts/install.py` 会自动同步 `server/` Python 依赖，并校验预编译好的单文件前端 `ui/dist/studio.html` 与 `data/showcase_cases.json`，普通用户安装 **无需 Node.js**。

---

## 🚀 在 Antigravity 中启动

安装完成后刷新 MCP 服务或重启一次 Antigravity，即可通过以下任意方式打开 **GPT Image 画布**：

1. **左侧边栏全局入口**：点击 Antigravity 左侧边栏中的 **GPT Image 画布** 图标，全屏打开创作画布。
2. **右侧辅助面板（`+` 菜单）**：点击侧边面板右上角 **`+`** → 选择 **GPT Image 画布**。
3. **对话触发**：直接向 AI 发送：
   - `"打开 GPT Image 画布"`
   - `"在 GPT Image 画布里搜索电商产品摄影提示词"`

---

## 🔐 API 配置优先级与安全机制

插件按以下优先级自动读取端点与密钥：

1. **画布右上角「设置」面板保存的配置**（持久化在 `${PLUGIN_DATA}/settings.json`，自动设为 `0600` 仅当前用户可读）；
2. **系统环境变量**：
   - 密钥：`GPT_IMAGE_API_KEY` / `OPENAI_API_KEY` / `ZHIENT_API_KEY`
   - 端点：`GPT_IMAGE_BASE_URL` / `OPENAI_BASE_URL` / `ZHIENT_BASE_URL`
   - 默认模型：`GPT_IMAGE_DEFAULT_MODEL` / `ZHIENT_DEFAULT_MODEL`
3. **本机 `.env` 自动兼容**（若本机已存在兼容 `.env` 文件则只读继承）；
4. **默认端点**：`https://api.openai.com/v1`，默认模型 `gpt-image-2.6-flare`。

> **安全说明**：原始 API Key 绝不传入大模型上下文或前端明文状态（界面仅显示脱敏前缀如 `sk-pr...89ab`），所有异常信息在输出前自动执行密钥脱敏。

---

## 🎯 支持的模型与画幅

| 类别 | 支持选项 | 说明 |
| :--- | :--- | :--- |
| **图像模型** | `gpt-image-2.6-flare`、`gpt-image-2.6-sunburst`、`gpt-image-2.6`、`gpt-image-2.5-flare`、`gpt-image-2.5-sunburst`、`gpt-image-2`、`gpt-image-1.5`、`gpt-image-1` | 自动从端点 `/v1/models` 实时拉取并带静态清单兜底 |
| **画幅预设** | `auto`、`1024x1024`（`1:1`）、`1536x1024`（`3:2`）、`1024x1536`（`2:3`）、`16:9`（`1920×1080`）、`9:16`（`1080×1920`） | `16:9` 与 `9:16` 自动执行保护头部的 Lanczos 比例裁切 |
| **参考图上限** | 单次编辑最多 `8` 张本地参考图 | 支持点击选择、拖入、`⌘V`/`Ctrl+V` 粘贴、历史作品或灵感图直接导入 |
| **并发张数** | 单次 `1` / `2` / `4` 张 | 异步并发请求，画廊顶部实时展示完成进度 |

---

## 🏗️ 架构概览

```mermaid
flowchart LR
    A["Antigravity 宿主与对话助手"] <-->|"MCP stdio"| B["server/server.py (Python + MCPServer)"]
    B <-->|"JSON-RPC postMessage"| C["ui/dist/studio.html (单文件 MCP App)"]
    B -->|"HTTPS OpenAI 协议"| D["/v1/images/generations 与 /v1/images/edits"]
    B -->|"案例库与本地缓存"| E["data/showcase_cases.json 与 ${PLUGIN_DATA}"]
```

---

## 🛠️ 本地开发与测试

```bash
# 从 GitHub 同步最新开源提示词案例库（MIT）
python3 scripts/sync_showcase.py

# 类型检查并重新构建单文件 MCP App 前端（需 Node.js 18+）
cd ui && npm install && npm run typecheck && npm run build

# 运行后端单元测试与集成测试
cd server && uv sync --extra dev && uv run pytest -v
```

---

## 🧩 姊妹插件推荐

如果你还希望在 Antigravity 中直接驱动 **Google Flow（Veo 3.1 / Omni 1.2 / Nano Banana）** 生成视频与图片，欢迎同时安装：

- **[antigravity-gflow — Google Flow Studio](https://github.com/zhiweicoding/antigravity-gflow)**：Chrome MV3 后台静默标签页驱动 + 即梦风格全屏视觉工作台。

---

## 🙏 开源致谢与协议

- **本项目源码**：基于 [MIT License](LICENSE) 开源；
- **灵感广场提示词与案例数据**：整理自开源项目 [`freestylefly/awesome-gpt-image-2`](https://github.com/freestylefly/awesome-gpt-image-2)（MIT License）。
