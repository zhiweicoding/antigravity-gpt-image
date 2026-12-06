# GPT Image 画布 (`gpt-image`) Safety & Usage Rules

1. **Never print or commit API keys or secrets**: Never read, print, log, or commit `${PLUGIN_DATA}/settings.json`, local `.env` files, or raw API keys (`sk-...`). Only inspect redacted status (`api_key_configured`, `api_key_masked`).
2. **Validate reference image paths before calling `gpt_image_edit`**: Confirm every path in `reference_images` is an existing local image file before dispatching an edit job.
3. **Prefer `open_gpt_image_studio` for visual browsing & prompt replication**: When the user wants to browse categorized prompt inspiration, compare creations, drag-and-drop reference images, or replicate showcase prompts interactively, open the Studio panel via `open_gpt_image_studio`.
