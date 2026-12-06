<div align="center">

<img src="assets/logo.svg" alt="GPT Image Canvas Logo" width="88" height="88" />

# GPT Image Canvas (`antigravity-gpt-image`)

**Antigravity용 인터랙티브 이미지 생성·편집 캔버스(MCP App) — 텍스트-투-이미지, 다중 레퍼런스 이미지 편집, 그리고 클릭 한 번으로 프롬프트를 복제할 수 있는 546개 이상의 카테고리별 오픈소스 프롬프트 쇼케이스를 제공합니다.**

[English](README.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | **한국어**

[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Windows%20%7C%20Linux-0ea5e9.svg)](#수동-설치)
[![MCP App](https://img.shields.io/badge/Antigravity-MCP%20App-6366f1.svg)](#antigravity에서-실행하기)
[![Prompt Library](https://img.shields.io/badge/Prompt%20Showcase-546%2B%20Cases%20(13%20Categories)-f59e0b.svg)](#주요-기능)

</div>

---

![GPT Image Canvas 다크 테마 미리보기](assets/preview-dark.png)

<details>
<summary>라이트 갤러리 테마 미리보기</summary>

![GPT Image Canvas 라이트 테마 미리보기](assets/preview-light.png)

</details>

---

## 🤖 AI 한 줄 자동 설치 (권장)

아래 프롬프트를 **Antigravity**(또는 Claude Code / Codex CLI)에 그대로 전달하면 저장소 클론, Python 의존성 동기화, 플러그인 연결까지 자동으로 완료됩니다:

```text
https://github.com/zhiweicoding/antigravity-gpt-image 에서 GPT Image Canvas를 설치해 주세요:
1. 저장소를 ~/.gemini/config/plugins/gpt-image (Windows는 %USERPROFILE%\.gemini\config\plugins\gpt-image) 경로로 클론합니다.
2. 해당 폴더에서 python3 scripts/install.py 를 실행해 Python uv 환경을 동기화하고 UI 번들 및 쇼케이스 카탈로그를 확인합니다.
3. Antigravity 재시작 또는 새로고침 후 사이드바, 사이드 패널 "+" 메뉴, 채팅에서 "GPT Image 画布"를 여는 방법을 안내해 주세요.
```

---

## ✨ 주요 기능

- **상단 중앙 올인원 컴포저 (텍스트 생성 + 다중 레퍼런스 편집)**
  - **이미지 생성 (`文生图`)**: 깔끔한 중앙 입력창에서 모델, 화면 비율/해상도(`auto`, `1:1`, `3:2`, `2:3`, `16:9`, `9:16`), 동시 생성 수량(`1–4`장)을 선택하고 `⌘+Enter` / `Ctrl+Enter`로 즉시 생성할 수 있습니다.
  - **이미지 편집 (`编辑图片`)**: 최대 **8장의 레퍼런스 이미지**를 파일 선택, 드래그 앤 드롭, `⌘V` / `Ctrl+V` 클립보드 붙여넣기, **내 작품**에서 불러오기 또는 쇼케이스 작품에서 바로 가져와 편집할 수 있습니다.
- **카테고리별 오픈소스 프롬프트 쇼케이스 (`13`개 카테고리 · `546+`개 사례)**
  - MIT 라이선스 오픈소스 저장소 [`freestylefly/awesome-gpt-image-2`](https://github.com/freestylefly/awesome-gpt-image-2)의 **546개 GPT Image 2 / 2.5 프롬프트 및 결과 이미지**를 내장했습니다.
  - **13개 카테고리**(포스터·타이포그래피, 사진·실사, UI·인터페이스, 일러스트·아트, 차트·인포그래픽, 제품·이커머스, 캐릭터·인물, 브랜드·로고, 장면·스토리텔링, 역사·클래식, 건축·공간, 문서·출판, 크리에이티브)와 다중 키워드 검색, **추천(Featured)** 및 **Image-to-Image 템플릿** 필터를 지원합니다.
  - **원클릭 프롬프트 복제 및 리믹스**: 카드에 마우스를 올리거나 클릭해 전체 프롬프트를 확인하고, **프롬프트 복제**로 프롬프트·권장 비율·레퍼런스 안내를 자동 입력하거나 **이 이미지로 편집**을 눌러 즉시 레퍼런스 이미지로 사용할 수 있습니다.
- **OpenAI 호환 API 지원 및 안정적인 처리**
  - OpenAI 공식 API(`https://api.openai.com/v1`), OpenRouter 및 호환 `/v1/images/generations`, `/v1/images/edits` 엔드포인트(`gpt-image-2.6-flare`, `gpt-image-2.6-sunburst`, `gpt-image-2.6`, `gpt-image-2.5-*`, `gpt-image-2`, `gpt-image-1.5`, `gpt-image-1`)와 완벽히 호환됩니다.
  - 멀티파트 필드(`image[]` → `image`) 및 크기 자동 폴백과 `16:9`(`1920×1080`), `9:16`(`1080×1920`) 인물 보호 Lanczos 크롭·리사이즈를 지원합니다.
- **3단계 이미지 로딩 폴백 & 호스트 테마 동기화**
  - `jsDelivr CDN → GitHub Raw → 로컬 백엔드 캐시` 3단계 폴백으로 안정적인 이미지 로딩을 보장하며, 즐겨찾기 및 Antigravity 라이트/다크 테마 자동 연동을 지원합니다.

---

## 📦 수동 설치

### 사전 요구 사항

- **[uv](https://docs.astral.sh/uv/)** (Python 3.12+ MCP 서버 가상환경 자동 관리)
- **Antigravity**
- OpenAI 또는 호환 이미지 생성 API 키 (설치 후 우측 상단 설정에서 언제든 입력 가능)

### 설치 명령어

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

> 사전 빌드된 단일 HTML UI(`ui/dist/studio.html`)와 쇼케이스 데이터(`data/showcase_cases.json`)가 포함되어 있어 일반 사용자는 **Node.js 없이** 바로 사용할 수 있습니다.

---

## 🚀 Antigravity에서 실행하기

설치 후 MCP 서버를 새로고침하거나 Antigravity를 재시작한 다음, 아래 방법 중 하나로 **GPT Image 画布**를 여세요:

1. **왼쪽 사이드바 (전체 화면)**: 사이드바의 **GPT Image 画布** 아이콘 클릭
2. **사이드 패널 (`+` 메뉴)**: 사이드 패널 상단 **`+`** 버튼 → **GPT Image 画布** 선택
3. **채팅 명령**: `"GPT Image 画布 열어줘"` 또는 `"打开 GPT Image 画布"` 입력

---

## 🔐 API 설정 우선순위 및 보안

1. **스튜디오 설정 드로어** (우측 상단 톱니바퀴 → `${PLUGIN_DATA}/settings.json`에 `0600` 권한으로 저장)
2. **환경 변수**: `GPT_IMAGE_API_KEY` / `OPENAI_API_KEY` / `ZHIENT_API_KEY`, `GPT_IMAGE_BASE_URL` / `OPENAI_BASE_URL` / `ZHIENT_BASE_URL`
3. **로컬 `.env` 자동 감지** (존재 시 읽기 전용 참조)
4. **기본값**: `https://api.openai.com/v1` / `gpt-image-2.6-flare`

> **보안 원칙**: 원본 API 키는 모델 컨텍스트나 UI 상태에 노출되지 않으며(마스킹된 접두/접미사만 표시), 오류 로그에서도 자동으로 마스킹 처리됩니다.

---

## 🛠️ 로컬 개발 및 테스트

```bash
# GitHub에서 최신 오픈소스 프롬프트 쇼케이스 동기화 (MIT)
python3 scripts/sync_showcase.py

# 타입 체크 및 단일 파일 MCP App 프론트엔드 빌드 (Node.js 18+ 필요)
cd ui && npm install && npm run typecheck && npm run build

# 백엔드 단위 및 통합 테스트 실행
cd server && uv sync --extra dev && uv run pytest -v
```

---

## 🧩 함께 쓰면 좋은 플러그인

Antigravity에서 **Google Flow(Veo 3.1 / Omni 1.2 / Nano Banana)** 영상·이미지 생성까지 함께 사용하고 싶다면 자매 프로젝트도 확인해 보세요:

- **[antigravity-gflow — Google Flow Studio](https://github.com/zhiweicoding/antigravity-gflow)**：Chrome MV3 백그라운드 탭 자동화 + 비주얼 갤러리 워크벤치.

---

## 🙏 출처 및 라이선스

- **플러그인 소스 코드**: [MIT License](LICENSE)
- **프롬프트 쇼케이스 데이터**: [`freestylefly/awesome-gpt-image-2`](https://github.com/freestylefly/awesome-gpt-image-2) (MIT License) 기반 정리.
