export interface CategorySummary {
  id: string;
  label_cn: string;
  count: number;
}

export interface ShowcaseCase {
  id: number;
  title: string;
  category: string;
  category_cn: string;
  styles: string[];
  scenes: string[];
  featured: boolean;
  needs_ref: boolean;
  suggested_size: string;
  prompt: string;
  prompt_preview: string;
  image_file: string;
  image_url: string;
  image_fallback_url: string;
  source_label?: string;
  source_url?: string;
  github_url?: string;
}

export interface ShowcasePage {
  ok: boolean;
  total: number;
  offset: number;
  limit: number;
  has_more: boolean;
  source_repo: string;
  license: string;
  synced_at: string;
  items: ShowcaseCase[];
}

export interface CreationItem {
  id: string;
  job_id?: string;
  kind: "generate" | "edit";
  prompt: string;
  revised_prompt?: string;
  model: string;
  size: string;
  final_size?: string;
  width?: number;
  height?: number;
  local_path: string;
  local_exists?: boolean;
  reference_images?: string[];
  source_case_id?: number;
  created_at: string;
  elapsed_s?: number;
}

export interface JobRecord {
  id: string;
  kind: "generate" | "edit";
  prompt: string;
  model: string;
  size: string;
  count: number;
  completed_count: number;
  summary: string;
  status: "running" | "succeeded" | "failed" | "cancelled";
  started_at: string;
  finished_at?: string | null;
  elapsed_seconds?: number;
  output_paths: string[];
  creation_ids: string[];
  reference_images: string[];
  source_case_id?: number;
  error?: string;
}

export interface StudioSettings {
  base_url: string;
  default_model: string;
  default_size: string;
  default_out_dir: string;
  api_key_configured: boolean;
  api_key_masked: string;
  api_key_source: "settings" | "env" | "zhient_env" | "none";
  cached_models: string[];
}

export interface ShowcaseMeta {
  source_repo: string;
  license: string;
  synced_at: string;
  total_cases: number;
  featured_count: number;
  edit_count: number;
  categories: CategorySummary[];
}

export interface StudioState {
  ok: boolean;
  updated_at?: string;
  initial_view?: string;
  initial_category?: string;
  settings: StudioSettings;
  models: string[];
  showcase_meta: ShowcaseMeta;
  initial_showcase: ShowcasePage;
  creations: CreationItem[];
  favorites: {
    cases: string[];
    creations: string[];
  };
  jobs: JobRecord[];
  notice?: string;
}
