---
name: gpt-image-studio
description: Open and drive GPT Image 画布 (GPT Image Canvas) for Antigravity — Text-to-Image generation, multi-reference image editing via OpenAI-compatible endpoints, local creations management, and 546+ categorized open-source prompt templates with 1-click replication.
---

# GPT Image 画布 (`gpt-image`)

This plugin provides an interactive **GPT Image Canvas (`GPT Image 画布`)** MCP App along with model-callable tools for generating, editing, browsing creations, and searching the categorized open-source prompt showcase (`freestylefly/awesome-gpt-image-2`, MIT).

## Core Tools (`gpt-image_studio`)

- `open_gpt_image_studio(view="canvas", category="all")`: Opens the interactive **GPT Image 画布** panel (side pane & sidebar) with the top prompt/reference composer, active job progress, recent creations, and categorized prompt showcase gallery.
- `gpt_image_generate(prompt, model="", size="auto", count=1, target_width=0, target_height=0, out_file="", source_case_id=0, wait=False, wait_timeout_sec=240)`: Generates 1–4 images from a text prompt (`POST /v1/images/generations`) asynchronously or synchronously.
- `gpt_image_edit(prompt, reference_images, model="", size="auto", count=1, target_width=0, target_height=0, out_file="", source_case_id=0, wait=False, wait_timeout_sec=240)`: Generates or edits 1–4 images conditioned on local reference images (`POST /v1/images/edits`).
- `gpt_image_job_status(job_id="")` / `gpt_image_cancel_job(job_id)`: Inspects live progress/outputs or cancels a running generation/edit job.
- `gpt_image_list_models(force_refresh=False)`: Lists available OpenAI-compatible image models from `/v1/models` (or static fallback).
- `gpt_image_list_showcase(category="all", search="", featured_only=False, edit_only=False, favorites_only=False, offset=0, limit=24)`: Queries the categorized community prompt showcase library.
- `gpt_image_list_creations(search="", favorites_only=False, limit=40)`: Lists locally created/edited images stored by the studio.

## API Configuration Priority

1. Explicit settings saved via the Studio Settings drawer (`${PLUGIN_DATA}/settings.json`).
2. Environment variables (`GPT_IMAGE_API_KEY` / `OPENAI_API_KEY` / `ZHIENT_API_KEY`, `GPT_IMAGE_BASE_URL` / `OPENAI_BASE_URL` / `ZHIENT_BASE_URL`, `GPT_IMAGE_DEFAULT_MODEL` / `ZHIENT_DEFAULT_MODEL`).
3. Read-only auto-discovery of local `.env` files when present.
4. Default fallback (`https://api.openai.com/v1`, `gpt-image-2.6-flare`).
