<div align="center">

<img src="assets/logo.svg" alt="GPT Image Canvas Logo" width="88" height="88" />

# GPT Image Canvas (`antigravity-gpt-image`)

**Antigravity 向けビジュアル画像生成・編集キャンバス（MCP App）— テキストからの画像生成、マルチリファレンス画像編集、そしてワンクリックでプロンプトを再現できる 546 件以上のカテゴリ別オープンソース作品集を統合。**

[English](README.md) | [简体中文](README.zh-CN.md) | **日本語** | [한국어](README.ko.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Windows%20%7C%20Linux-0ea5e9.svg)](#手動インストール)
[![MCP App](https://img.shields.io/badge/Antigravity-MCP%20App-6366f1.svg)](#antigravity-での起動方法)
[![Prompt Library](https://img.shields.io/badge/Prompt%20Showcase-546%2B%20Cases%20(13%20Categories)-f59e0b.svg)](#主な機能)

</div>

---

![GPT Image Canvas ダークモードプレビュー](assets/preview-dark.png)

<details>
<summary>ライトギャラリーテーマのプレビューを見る</summary>

![GPT Image Canvas ライトモードプレビュー](assets/preview-light.png)

</details>

---

## 🤖 AI に一言で自動インストールさせる（推奨）

以下のプロンプトをそのまま **Antigravity**（または Claude Code / Codex CLI）に送信すると、リポジトリのクローン、依存関係のセットアップ、プラグインのリンクまで自動で完了します：

```text
https://github.com/zhiweicoding/antigravity-gpt-image から GPT Image Canvas をインストールしてください：
1. リポジトリを ~/.gemini/config/plugins/gpt-image（Windows の場合は %USERPROFILE%\.gemini\config\plugins\gpt-image）にクローンする。
2. フォルダ内で python3 scripts/install.py を実行し、Python uv 環境の同期と UI バンドル・ショーケースデータの検証を行う。
3. Antigravity を再起動／リロードした後、サイドバー・サイドペインの「+」メニュー・チャットから「GPT Image 画布」を開く方法を案内する。
```

---

## ✨ 主な機能

- **上部中央の統合クリエイターボックス（Text-to-Image & 画像編集）**
  - **画像生成 (`文生图`)**：モデル、アスペクト比／解像度（`auto`, `1:1`, `3:2`, `2:3`, `16:9`, `9:16`）、同時生成枚数（`1〜4` 枚）を直感的に選択し、`⌘+Enter` / `Ctrl+Enter` で即座に生成開始。
  - **画像編集 (`编辑图片`)**：最大 **8 枚の参照画像** に対応。ファイル選択、ドラッグ＆ドロップ、`⌘V` / `Ctrl+V` ペースト、「マイ作品」からの選択、さらにはショーケース作品のワンクリック引用も可能です。
- **カテゴリ別プロンプト・ショーケース（13 カテゴリ・546 件以上）**
  - MIT ライセンスのオープンソース集 [`freestylefly/awesome-gpt-image-2`](https://github.com/freestylefly/awesome-gpt-image-2) から厳選された **546 件の GPT Image 2 / 2.5 プロンプト＆作例** を収録。
  - **13 カテゴリ**（ポスター・タイポグラフィ、写真・リアル、UI デザイン、イラスト・アート、チャート・インフォグラフィック、EC・プロダクト、キャラクター・人物、ブランド・ロゴ、シーン・ストーリー、歴史・クラシック、建築・空間、ドキュメント・出版、その他クリエイティブ）＋キーワード検索＋「注目作」「参照画像あり (Image-to-Image)」フィルタに対応。
  - **ワンクリック再現＆リミックス**：任意のカードをクリックまたはホバーし、**プロンプトを複製**（プロンプト・推奨サイズ・参照画像ガイドを自動入力）または **この画像で編集**（作例画像をそのまま参照画像へセット）を実行できます。
- **OpenAI 互換 API 対応 & 高耐久リクエスト制御**
  - OpenAI 公式 API（`https://api.openai.com/v1`）、OpenRouter、その他互換 `/v1/images/generations`・`/v1/images/edits` エンドポイント（`gpt-image-2.6-flare`, `gpt-image-2.6-sunburst`, `gpt-image-2.6`, `gpt-image-2.5-*`, `gpt-image-2`, `gpt-image-1.5`, `gpt-image-1`）に対応。
  - `image[]` / `image` マルチパート互換フォールバックや、`16:9`（`1920×1080`）・`9:16`（`1080×1920`）の人物頭部保護付き Lanczos クロップ＆リサイズを自動処理します。
- **3 段階画像フォールバック & ホスト連動テーマ**
  - ショーケース画像は `jsDelivr CDN → GitHub Raw → ローカルバックエンドキャッシュ` の 3 段階でフォールバック読み込み。お気に入り保存や Antigravity のダーク／ライトテーマ自動追従も備えています。

---

## 📦 手動インストール

### 動作要件

- **[uv](https://docs.astral.sh/uv/)**（Python 3.12+ MCP サーバー環境を自動構築）
- **Antigravity**
- OpenAI または互換 API キー（インストール後に UI 右上の設定ドロワーから設定可能）

### インストール手順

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

> ビルド済みの単一ファイル UI（`ui/dist/studio.html`）とショーケースデータ（`data/showcase_cases.json`）が同梱されているため、通常利用に **Node.js は不要** です。

---

## 🚀 Antigravity での起動方法

インストール後に MCP サーバーを再読み込みするか Antigravity を再起動し、以下のいずれかの方法で開きます：

1. **左サイドバー（グローバルビュー）**：左サイドバーの **GPT Image 画布** アイコンをクリック。
2. **サイドペイン（`+` メニュー）**：サイドペイン右上の **`+`** から **GPT Image 画布** を選択。
3. **チャットから起動**：`「GPT Image 画布 を開いて」` と送信。

---

## 🔐 API 設定とセキュリティ

認証情報は以下の優先順位で自動解決されます：

1. **スタジオ設定ドロワー**（右上の歯車アイコン → `${PLUGIN_DATA}/settings.json` にパーミッション `0600` で保存）
2. **環境変数**：`GPT_IMAGE_API_KEY` / `OPENAI_API_KEY` / `ZHIENT_API_KEY`、`GPT_IMAGE_BASE_URL` / `OPENAI_BASE_URL` / `ZHIENT_BASE_URL`
3. **ローカル `.env` 自動検出**（存在する場合のみ読み取り専用で参照）
4. **デフォルト設定**：`https://api.openai.com/v1` / `gpt-image-2.6-flare`

> 生の API キーはモデルコンテキストや UI 状態へ一切出力されず（マスク表記のみ表示）、エラーメッセージからも自動的に伏せ字処理されます。

---

## 🛠️ ローカル開発・テスト

```bash
# GitHub から最新プロンプトショーケースを同期 (MIT)
python3 scripts/sync_showcase.py

# フロントエンドの型チェック＆単一 HTML ビルド (Node.js 18+ が必要)
cd ui && npm install && npm run typecheck && npm run build

# バックエンドの単体・結合テストを実行
cd server && uv sync --extra dev && uv run pytest -v
```

---

## 🧩 関連プラグイン

Antigravity から **Google Flow（Veo 3.1 / Omni 1.2 / Nano Banana）** で動画・画像を生成したい場合は、姉妹プラグインもぜひご覧ください：

- **[antigravity-gflow — Google Flow Studio](https://github.com/zhiweicoding/antigravity-gflow)**：Chrome MV3 バックグラウンドタブ連携＋ビジュアルギャラリーワークベンチ。

---

## 🙏 クレジット & ライセンス

- **プラグインコード**：[MIT License](LICENSE)
- **プロンプトショーケースデータ**：[`freestylefly/awesome-gpt-image-2`](https://github.com/freestylefly/awesome-gpt-image-2)（MIT License）より収録・整理。
