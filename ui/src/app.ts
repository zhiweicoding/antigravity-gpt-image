import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";
import type {
  CategorySummary,
  CreationItem,
  JobRecord,
  ShowcaseCase,
  ShowcasePage,
  StudioState,
} from "./types";

type MainView = "canvas" | "creations" | "favorites";
type ComposerMode = "generate" | "edit";
type PopoverKind = null | "model" | "size" | "count" | "ref-picker";
type DrawerKind = null | "settings" | "jobs";

interface AttachedRef {
  path: string;
  name: string;
  preview?: string;
}

interface ModalState {
  kind: "case" | "creation";
  showcase?: ShowcaseCase;
  creation?: CreationItem;
  fullUrl: string;
  loading: boolean;
  error: string;
}

const app = new App({ name: "GPT Image 画布", version: "0.1.0" }, {});

let state: StudioState | null = null;
let mainView: MainView = "canvas";
let composerMode: ComposerMode = "generate";
let openPopover: PopoverKind = null;
let activeDrawer: DrawerKind = null;
let themeMode: "light" | "dark" = "light";
let userOverrodeTheme = false;
let canUpdateContext = false;

let activeCategory = "all";
let showcaseSearch = "";
let featuredOnly = false;
let editOnly = false;
let creationsSearch = "";

let showcaseItems: ShowcaseCase[] = [];
let showcaseTotal = 0;
let showcaseHasMore = false;
let showcaseLoading = false;

let modal: ModalState | null = null;
let pollTimer: number | null = null;
let toastTimer: number | null = null;
let searchDebounce: number | null = null;
let copiedKey = "";
let copiedTimer: number | null = null;
let errorBanner = "";
let toast: { kind: "ok" | "busy" | "error"; text: string } | null = null;

// Caches for local thumbnails and GitHub fallback data URIs
const localPreviewCache = new Map<string, string>();
const localPreviewInFlight = new Set<string>();
const showcaseFallbackCache = new Map<number, string>();
const showcaseStageMap = new Map<number, number>(); // case_id -> 0=cdn, 1=raw, 2=backend-cache

// Concurrency-capped backend image queue (max 6)
const fetchQueue: Array<() => Promise<void>> = [];
let fetchActive = 0;
const MAX_CONCURRENT_FETCHES = 6;

const form = {
  prompt: "",
  model: "",
  size: "auto",
  count: 1,
  refs: [] as AttachedRef[],
  sourceCase: null as ShowcaseCase | null,
};

let starterCursor = 0;

// ==================== Crisp SVG Icons ====================

const BRAND_SVG = `<svg class="brand-icon" viewBox="0 0 96 96" fill="none" aria-hidden="true">
  <defs>
    <linearGradient id="gi-bg" x1="8" y1="8" x2="88" y2="88" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#0B1120"/><stop offset="100%" stop-color="#1E1B4B"/>
    </linearGradient>
    <linearGradient id="gi-fr" x1="16" y1="16" x2="80" y2="80" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#34D399"/><stop offset="50%" stop-color="#38BDF8"/><stop offset="100%" stop-color="#818CF8"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="88" height="88" rx="22" fill="url(#gi-bg)"/>
  <rect x="19" y="21" width="58" height="54" rx="14" stroke="url(#gi-fr)" stroke-width="5" fill="#0F172A" fill-opacity="0.5"/>
  <circle cx="35" cy="38" r="5.5" fill="#FDE68A"/>
  <path d="M23 64L38.5 47.5C40.1 45.8 42.8 45.8 44.4 47.5L53 56.5L59.2 50.2C60.8 48.6 63.4 48.6 65 50.2L73 58.5V65C73 68.3 70.3 71 67 71H29C25.7 71 23 68.3 23 65V64Z" fill="url(#gi-fr)"/>
  <path d="M67 16L69.5 23.5L77 26L69.5 28.5L67 36L64.5 28.5L57 26L64.5 23.5L67 16Z" fill="#fff"/>
</svg>`;

const ICO = {
  spark: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z"/></svg>`,
  edit: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>`,
  image: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/></svg>`,
  plus: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>`,
  search: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>`,
  heart: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/></svg>`,
  heartFill: `<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor"><path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/></svg>`,
  copy: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>`,
  check: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>`,
  folder: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>`,
  settings: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>`,
  queue: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>`,
  moon: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`,
  sun: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/></svg>`,
  close: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>`,
  chevron: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>`,
  external: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>`,
  wand: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 4V2"/><path d="M15 16v-2"/><path d="M8 9h2"/><path d="M20 9h2"/><path d="M17.8 11.8 19 13"/><path d="M15 9h.01"/><path d="M17.8 6.2 19 5"/><path d="m3 21 9-9"/><path d="M12.2 6.2 11 5"/></svg>`,
  trash: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>`,
};

const SIZE_OPTIONS = [
  { id: "auto", label: "自动比例", desc: "由模型智能判断画幅", icon: "r-auto" },
  { id: "1024x1024", label: "1:1 方形", desc: "1024 × 1024", icon: "r-1-1" },
  { id: "1536x1024", label: "3:2 横图", desc: "1536 × 1024", icon: "r-3-2" },
  { id: "1024x1536", label: "2:3 竖图", desc: "1024 × 1536", icon: "r-2-3" },
  { id: "16:9", label: "16:9 宽屏", desc: "自动裁切输出 1920 × 1080", icon: "r-16-9" },
  { id: "9:16", label: "9:16 竖屏", desc: "自动裁切输出 1080 × 1920", icon: "r-9-16" },
];

// ==================== Helpers ====================

function esc(str: unknown): string {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function basename(path: string): string {
  const parts = (path || "").split(/[\\/]/);
  return parts[parts.length - 1] || path;
}

function shortTime(iso?: string | null): string {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso.slice(0, 16);
    const pad = (n: number) => String(n).padStart(2, "0");
    return `${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  } catch {
    return iso.slice(0, 16);
  }
}

function formatModelLabel(modelId: string): string {
  const map: Record<string, string> = {
    "gpt-image-2.6-flare": "GPT Image 2.6 Flare",
    "gpt-image-2.6-sunburst": "GPT Image 2.6 Sunburst",
    "gpt-image-2.6": "GPT Image 2.6",
    "gpt-image-2.5-flare": "GPT Image 2.5 Flare",
    "gpt-image-2.5-sunburst": "GPT Image 2.5 Sunburst",
    "gpt-image-2": "GPT Image 2",
    "gpt-image-1.5": "GPT Image 1.5",
    "gpt-image-1": "GPT Image 1",
  };
  return map[modelId] || modelId;
}

function sizeOptionOf(id: string) {
  return SIZE_OPTIONS.find((s) => s.id === id) || SIZE_OPTIONS[0];
}

function showToast(kind: "ok" | "busy" | "error", text: string): void {
  toast = { kind, text };
  if (toastTimer !== null) window.clearTimeout(toastTimer);
  if (kind !== "busy") {
    toastTimer = window.setTimeout(() => {
      toast = null;
      toastTimer = null;
      const el = document.getElementById("toast-bar");
      if (el) el.remove();
    }, 3200);
  }
  renderToastOnly();
}

function clearToast(): void {
  toast = null;
  if (toastTimer !== null) {
    window.clearTimeout(toastTimer);
    toastTimer = null;
  }
  const el = document.getElementById("toast-bar");
  if (el) el.remove();
}

function renderToastOnly(): void {
  const existing = document.getElementById("toast-bar");
  if (existing) existing.remove();
  if (!toast) return;
  const div = document.createElement("div");
  div.id = "toast-bar";
  div.className = `toast ${toast.kind}`;
  div.innerHTML =
    toast.kind === "busy"
      ? `<div class="boot-spinner" style="width:14px;height:14px;border-width:2px;border-top-color:#fff"></div><span>${esc(toast.text)}</span>`
      : `<span>${esc(toast.text)}</span>`;
  document.body.appendChild(div);
}

function applyTheme(mode: "light" | "dark", persist = true): void {
  themeMode = mode;
  document.documentElement.dataset.theme = mode;
  if (persist) {
    userOverrodeTheme = true;
    try {
      window.localStorage.setItem("gpt-image-theme", mode);
    } catch {
      /* opaque sandbox */
    }
  }
}

function loadSavedTheme(): void {
  try {
    const saved = window.localStorage.getItem("gpt-image-theme");
    if (saved === "light" || saved === "dark") {
      themeMode = saved;
      userOverrodeTheme = true;
      document.documentElement.dataset.theme = saved;
    }
  } catch {
    /* ignore */
  }
}

async function callTool<T = Record<string, unknown>>(name: string, args: Record<string, unknown> = {}): Promise<T | null> {
  try {
    const res = await app.callServerTool({ name, arguments: args });
    const sc = (res as { structuredContent?: T; isError?: boolean }).structuredContent;
    if ((res as { isError?: boolean }).isError) {
      const errText =
        (sc as unknown as { error?: string })?.error ||
        res.content?.map((c) => (c.type === "text" ? c.text : "")).join("\n") ||
        "操作失败";
      showToast("error", errText);
      errorBanner = errText;
      renderPreservingFocus();
      return null;
    }
    return sc ?? (res as unknown as T);
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    showToast("error", msg);
    return null;
  }
}

// ==================== Concurrency-Capped Image Queue ====================

function enqueueFetch(task: () => Promise<void>): void {
  fetchQueue.push(task);
  drainQueue();
}

function drainQueue(): void {
  while (fetchActive < MAX_CONCURRENT_FETCHES && fetchQueue.length > 0) {
    const job = fetchQueue.shift()!;
    fetchActive += 1;
    void job().finally(() => {
      fetchActive -= 1;
      drainQueue();
    });
  }
}

function hydrateImages(): void {
  // 1. Local creations & uploaded refs
  const localImgs = document.querySelectorAll<HTMLImageElement>("img[data-local-preview]");
  localImgs.forEach((img) => {
    const lp = img.dataset.localPreview || "";
    if (!lp) return;
    const cached = localPreviewCache.get(lp);
    if (cached && cached !== "ERR") {
      if (img.src !== cached) img.src = cached;
      return;
    }
    if (cached === "ERR" || localPreviewInFlight.has(lp)) return;
    localPreviewInFlight.add(lp);
    enqueueFetch(async () => {
      const res = await callTool<{ ok: boolean; data_uri?: string }>("app_get_media_preview", {
        local_path: lp,
        max_px: 560,
      });
      localPreviewInFlight.delete(lp);
      const uri = res?.ok && res.data_uri ? res.data_uri : "ERR";
      localPreviewCache.set(lp, uri);
      if (uri !== "ERR") {
        document.querySelectorAll<HTMLImageElement>(`img[data-local-preview="${CSS.escape(lp)}"]`).forEach((el) => {
          el.src = uri;
        });
      }
    });
  });

  // 2. Showcase images: attach resilient onerror fallback chain
  const caseImgs = document.querySelectorAll<HTMLImageElement>("img[data-case-id]");
  caseImgs.forEach((img) => {
    const cid = Number(img.dataset.caseId || 0);
    if (!cid) return;
    const cachedUri = showcaseFallbackCache.get(cid);
    if (cachedUri && cachedUri !== "ERR") {
      if (img.src !== cachedUri) img.src = cachedUri;
      return;
    }
    if (img.dataset.wired) return;
    img.dataset.wired = "1";
    img.addEventListener("error", () => {
      const stage = showcaseStageMap.get(cid) ?? 0;
      const fallbackUrl = img.dataset.fallbackUrl || "";
      if (stage === 0 && fallbackUrl) {
        showcaseStageMap.set(cid, 1);
        img.src = fallbackUrl;
        return;
      }
      if (stage < 2) {
        showcaseStageMap.set(cid, 2);
        enqueueFetch(async () => {
          const res = await callTool<{ ok: boolean; data_uri?: string }>("app_get_showcase_image", {
            case_id: cid,
            full: false,
          });
          const uri = res?.ok && res.data_uri ? res.data_uri : "ERR";
          showcaseFallbackCache.set(cid, uri);
          if (uri !== "ERR") {
            document.querySelectorAll<HTMLImageElement>(`img[data-case-id="${cid}"]`).forEach((el) => {
              el.src = uri;
            });
          }
        });
      }
    });
  });
}

// ==================== State & Data Operations ====================

function applyState(next: StudioState, isFirstLoad: boolean): void {
  state = next;
  if (isFirstLoad) {
    if (next.initial_view === "creations" || next.initial_view === "favorites") {
      mainView = next.initial_view;
    }
    if (next.initial_category) {
      activeCategory = next.initial_category;
    }
    if (!form.model && next.settings.default_model) {
      form.model = next.settings.default_model;
    }
    if (next.settings.default_size) {
      form.size = next.settings.default_size;
    }
    if (next.initial_showcase) {
      showcaseItems = next.initial_showcase.items || [];
      showcaseTotal = next.initial_showcase.total || 0;
      showcaseHasMore = Boolean(next.initial_showcase.has_more);
    }
  }
  if (!form.model && next.models?.length) {
    form.model = next.settings.default_model || next.models[0];
  }
  if (next.notice) {
    showToast("ok", next.notice);
  }
  syncPolling();
  renderPreservingFocus();
}

async function fetchShowcasePage(append = false): Promise<void> {
  showcaseLoading = true;
  if (!append) renderPreservingFocus();
  const offset = append ? showcaseItems.length : 0;
  const res = await callTool<ShowcasePage>("gpt_image_list_showcase", {
    category: activeCategory,
    search: showcaseSearch,
    featured_only: featuredOnly,
    edit_only: editOnly,
    favorites_only: false,
    offset,
    limit: 24,
  });
  showcaseLoading = false;
  if (res?.ok) {
    showcaseItems = append ? [...showcaseItems, ...(res.items || [])] : res.items || [];
    showcaseTotal = res.total || 0;
    showcaseHasMore = Boolean(res.has_more);
  }
  renderPreservingFocus();
}

async function refreshState(refreshModels = false): Promise<void> {
  const res = await callTool<StudioState>("app_get_state", { refresh_models: refreshModels });
  if (res?.ok) {
    applyState(res, false);
  }
}

function syncPolling(): void {
  const hasRunning = Boolean(state?.jobs?.some((j) => j.status === "running"));
  if (hasRunning && pollTimer === null) {
    pollTimer = window.setInterval(() => {
      void pollJobsSilently();
    }, 1800);
  } else if (!hasRunning && pollTimer !== null) {
    window.clearInterval(pollTimer);
    pollTimer = null;
  }
}

async function pollJobsSilently(): Promise<void> {
  if (!state) return;
  try {
    const res = await app.callServerTool({ name: "gpt_image_job_status", arguments: {} });
    const sc = (res as { structuredContent?: { ok?: boolean; jobs?: JobRecord[]; creations?: CreationItem[] } }).structuredContent;
    if (!sc?.ok || !sc.jobs) return;
    const prevRunning = state.jobs.filter((j) => j.status === "running").map((j) => j.id);
    state.jobs = sc.jobs;
    if (sc.creations) state.creations = sc.creations;
    const nowRunning = sc.jobs.filter((j) => j.status === "running").map((j) => j.id);
    for (const oldId of prevRunning) {
      if (!nowRunning.includes(oldId)) {
        const done = sc.jobs.find((j) => j.id === oldId);
        if (done?.status === "succeeded") {
          showToast("ok", `完成：${done.completed_count}/${done.count} 张图片已保存`);
        } else if (done?.status === "failed") {
          showToast("error", done.error || "生成失败");
        }
      }
    }
    syncPolling();
    if (!patchRunningStrip()) {
      renderPreservingFocus();
    }
  } catch {
    /* ignore transient poll failures */
  }
}

function patchRunningStrip(): boolean {
  if (!state || mainView !== "canvas") return false;
  const jobsEl = document.getElementById("live-jobs-zone");
  const recentEl = document.getElementById("recent-creations-zone");
  if (!jobsEl || !recentEl) return false;
  jobsEl.innerHTML = renderLiveJobsZone(state.jobs);
  recentEl.innerHTML = renderRecentCreationsZone(state.creations);
  hydrateImages();
  return true;
}

// ==================== Uploads, Drag & Drop, Paste ====================

async function uploadFileBlob(file: File): Promise<AttachedRef | null> {
  if (file.size > 20 * 1024 * 1024) {
    showToast("error", `文件 ${file.name} 超过 20 MB 上限`);
    return null;
  }
  const dataUrl = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("读取图片失败"));
    reader.readAsDataURL(file);
  });
  showToast("busy", `正在载入参考图 ${file.name}…`);
  const res = await callTool<{ ok: boolean; local_path?: string; filename?: string }>("app_upload_input_file", {
    filename: file.name || "pasted.png",
    data_base64: dataUrl,
  });
  clearToast();
  if (!res?.ok || !res.local_path) return null;
  localPreviewCache.set(res.local_path, dataUrl);
  return {
    path: res.local_path,
    name: res.filename || file.name,
    preview: dataUrl,
  };
}

function attachRef(ref: AttachedRef): void {
  if (form.refs.length >= 8) {
    showToast("error", "最多可添加 8 张参考图");
    return;
  }
  if (!form.refs.some((r) => r.path === ref.path)) {
    form.refs.push(ref);
  }
  composerMode = "edit";
  openPopover = null;
  renderPreservingFocus();
}

function pickLocalFiles(): void {
  const input = document.createElement("input");
  input.type = "file";
  input.accept = "image/png,image/jpeg,image/webp,image/gif,image/bmp";
  input.multiple = true;
  input.onchange = async () => {
    const files = Array.from(input.files || []);
    for (const f of files.slice(0, 8 - form.refs.length)) {
      const uploaded = await uploadFileBlob(f);
      if (uploaded) attachRef(uploaded);
    }
  };
  input.click();
}

// ==================== Replication & Submit ====================

function replicateCaseToComposer(c: ShowcaseCase, keepRefs = false): void {
  form.prompt = c.prompt;
  form.sourceCase = c;
  if (c.suggested_size && c.suggested_size !== "auto") {
    form.size = c.suggested_size;
  }
  if (c.needs_ref || (keepRefs && form.refs.length > 0)) {
    composerMode = "edit";
  } else if (!keepRefs) {
    composerMode = "generate";
  }
  mainView = "canvas";
  modal = null;
  openPopover = null;
  renderPreservingFocus();
  const scroller = document.getElementById("canvas-scroll");
  scroller?.scrollTo({ top: 0, behavior: "smooth" });
  window.setTimeout(() => {
    const ta = document.getElementById("prompt-input") as HTMLTextAreaElement | null;
    ta?.focus();
  }, 60);
  showToast(
    "ok",
    c.needs_ref
      ? `已复刻「${c.title}」提示词（请添加 1 张参考图后开始编辑）`
      : `已复刻「${c.title}」提示词到画布`,
  );
}

async function editUsingShowcaseImage(c: ShowcaseCase): Promise<void> {
  showToast("busy", `正在准备案例参考图 #${c.id}…`);
  const res = await callTool<{ ok: boolean; local_path?: string; filename?: string; preview_data_uri?: string }>(
    "app_stage_showcase_as_ref",
    { case_id: c.id },
  );
  clearToast();
  if (!res?.ok || !res.local_path) return;
  if (res.preview_data_uri) {
    localPreviewCache.set(res.local_path, res.preview_data_uri);
  }
  form.prompt = c.prompt;
  form.sourceCase = c;
  if (c.suggested_size && c.suggested_size !== "auto") {
    form.size = c.suggested_size;
  }
  form.refs = [
    {
      path: res.local_path,
      name: res.filename || `case_${c.id}.jpg`,
      preview: res.preview_data_uri || undefined,
    },
  ];
  composerMode = "edit";
  mainView = "canvas";
  modal = null;
  openPopover = null;
  renderPreservingFocus();
  const scroller = document.getElementById("canvas-scroll");
  scroller?.scrollTo({ top: 0, behavior: "smooth" });
  window.setTimeout(() => {
    (document.getElementById("prompt-input") as HTMLTextAreaElement | null)?.focus();
  }, 60);
  showToast("ok", `已将「${c.title}」设为参考图，可修改提示词后开始编辑`);
}

function editCreation(cr: CreationItem): void {
  if (!cr.local_path) return;
  const cached = localPreviewCache.get(cr.local_path);
  form.refs = [
    {
      path: cr.local_path,
      name: basename(cr.local_path),
      preview: cached && cached !== "ERR" ? cached : undefined,
    },
  ];
  form.prompt = cr.prompt || "";
  if (cr.model) form.model = cr.model;
  if (cr.size) form.size = cr.size;
  composerMode = "edit";
  mainView = "canvas";
  modal = null;
  openPopover = null;
  renderPreservingFocus();
  document.getElementById("canvas-scroll")?.scrollTo({ top: 0, behavior: "smooth" });
  window.setTimeout(() => {
    (document.getElementById("prompt-input") as HTMLTextAreaElement | null)?.focus();
  }, 60);
  showToast("ok", "已将作品填入参考图，描述想修改的细节即可继续编辑");
}

function replicateCreation(cr: CreationItem): void {
  form.prompt = cr.prompt || "";
  if (cr.model) form.model = cr.model;
  if (cr.size) form.size = cr.size;
  form.sourceCase = null;
  composerMode = "generate";
  mainView = "canvas";
  modal = null;
  renderPreservingFocus();
  document.getElementById("canvas-scroll")?.scrollTo({ top: 0, behavior: "smooth" });
  window.setTimeout(() => {
    (document.getElementById("prompt-input") as HTMLTextAreaElement | null)?.focus();
  }, 60);
  showToast("ok", "已复刻提示词与模型参数");
}

async function submitComposer(): Promise<void> {
  errorBanner = "";
  openPopover = null;
  const prompt = form.prompt.trim();
  if (!prompt) {
    showToast("error", "请输入画面描述或编辑指令");
    (document.getElementById("prompt-input") as HTMLTextAreaElement | null)?.focus();
    return;
  }
  if (!state?.settings.api_key_configured) {
    activeDrawer = "settings";
    showToast("error", "请先在右侧设置中配置 API Key");
    renderPreservingFocus();
    return;
  }
  const model = form.model || state.settings.default_model || state.models[0] || "gpt-image-2.6-flare";
  const sourceCaseId = form.sourceCase?.id || 0;

  if (composerMode === "edit") {
    if (!form.refs.length) {
      showToast("error", "编辑模式请先添加至少 1 张参考图（支持拖入、⌘V 粘贴或从作品选择）");
      return;
    }
    showToast("busy", "正在提交图片编辑任务…");
    const res = await callTool<{ ok: boolean; job?: JobRecord }>("gpt_image_edit", {
      prompt,
      reference_images: form.refs.map((r) => r.path),
      model,
      size: form.size || "auto",
      count: form.count,
      source_case_id: sourceCaseId,
    });
    clearToast();
    if (res?.ok && res.job && state) {
      state.jobs = [res.job, ...state.jobs.filter((j) => j.id !== res.job!.id)];
      syncPolling();
      renderPreservingFocus();
      showToast("ok", `已开始编辑 [${res.job.id}]`);
    }
  } else {
    showToast("busy", "正在提交生图任务…");
    const res = await callTool<{ ok: boolean; job?: JobRecord }>("gpt_image_generate", {
      prompt,
      model,
      size: form.size || "auto",
      count: form.count,
      source_case_id: sourceCaseId,
    });
    clearToast();
    if (res?.ok && res.job && state) {
      state.jobs = [res.job, ...state.jobs.filter((j) => j.id !== res.job!.id)];
      syncPolling();
      renderPreservingFocus();
      showToast("ok", `已开始生成 [${res.job.id}]`);
    }
  }
}

async function copyText(text: string, label: string, key = ""): Promise<void> {
  try {
    await navigator.clipboard.writeText(text);
    showToast("ok", `已复制${label}`);
  } catch {
    showToast("ok", `已复制：${text.slice(0, 40)}…`);
  }
  if (key) {
    copiedKey = key;
    if (copiedTimer !== null) window.clearTimeout(copiedTimer);
    copiedTimer = window.setTimeout(() => {
      copiedKey = "";
      copiedTimer = null;
      renderPreservingFocus();
    }, 1600);
    renderPreservingFocus();
  }
}

async function openCaseDetail(cid: number): Promise<void> {
  const found = showcaseItems.find((x) => x.id === cid);
  if (!found) return;
  const cached = showcaseFallbackCache.get(cid);
  modal = {
    kind: "case",
    showcase: found,
    fullUrl: cached && cached !== "ERR" ? cached : found.image_url,
    loading: false,
    error: "",
  };
  renderPreservingFocus();
}

async function openCreationDetail(creationId: string): Promise<void> {
  const found = state?.creations.find((x) => x.id === creationId);
  if (!found) return;
  const thumb = localPreviewCache.get(found.local_path);
  modal = {
    kind: "creation",
    creation: found,
    fullUrl: thumb && thumb !== "ERR" ? thumb : "",
    loading: true,
    error: "",
  };
  renderPreservingFocus();

  const res = await callTool<{ ok: boolean; data_uri?: string }>("app_get_full_image", {
    local_path: found.local_path,
  });
  if (modal && modal.kind === "creation" && modal.creation?.id === creationId) {
    modal.loading = false;
    if (res?.ok && res.data_uri) {
      modal.fullUrl = res.data_uri;
    } else if (!modal.fullUrl) {
      modal.error = "原图加载失败，可点击「访达」查看本地文件";
    }
    renderPreservingFocus();
  }
}

// ==================== Rendering ====================

function renderTopbar(s: StudioState): string {
  const runningCount = (s.jobs || []).filter((j) => j.status === "running").length;
  const favCount = (s.favorites?.cases?.length || 0) + (s.favorites?.creations?.length || 0);
  const apiOk = s.settings.api_key_configured;
  const modelShort = formatModelLabel(s.settings.default_model || s.models[0] || "GPT Image");

  return `
    <header class="topbar">
      <div class="topbar-left">
        <div class="brand">
          ${BRAND_SVG}
          <span class="brand-name">GPT Image 画布</span>
        </div>
        <nav class="nav-pills" aria-label="主视图">
          <button type="button" class="nav-pill ${mainView === "canvas" ? "active" : ""}" data-action="set-view" data-value="canvas">创作画布</button>
          <button type="button" class="nav-pill ${mainView === "creations" ? "active" : ""}" data-action="set-view" data-value="creations">
            <span>我的作品</span>
            ${s.creations.length ? `<span class="pill-count">${s.creations.length}</span>` : ""}
          </button>
          <button type="button" class="nav-pill ${mainView === "favorites" ? "active" : ""}" data-action="set-view" data-value="favorites">
            <span>已收藏</span>
            ${favCount ? `<span class="pill-count">${favCount}</span>` : ""}
          </button>
        </nav>
      </div>

      <div class="topbar-right">
        <button type="button" class="status-btn ${apiOk ? "ok" : "warn"}" data-action="open-drawer" data-value="settings" title="配置 API 端点与密钥">
          <span class="status-dot"></span>
          <span>${apiOk ? `已就绪 · ${esc(modelShort)}` : "未配置 API"}</span>
        </button>

        <button type="button" class="icon-btn" data-action="toggle-theme" title="切换明暗画廊主题">
          ${themeMode === "dark" ? ICO.sun : ICO.moon}
        </button>

        <button type="button" class="icon-btn ${activeDrawer === "jobs" ? "active" : ""}" data-action="open-drawer" data-value="jobs" title="生成任务队列">
          ${ICO.queue}
          ${runningCount > 0 ? `<span class="icon-badge">${runningCount}</span>` : ""}
        </button>

        <button type="button" class="icon-btn" data-action="open-folder" data-value="output" title="打开输出文件夹">
          ${ICO.folder}
        </button>

        <button type="button" class="icon-btn ${activeDrawer === "settings" ? "active" : ""}" data-action="open-drawer" data-value="settings" title="API 与画布设置">
          ${ICO.settings}
        </button>
      </div>
    </header>
  `;
}

function renderHeroComposer(s: StudioState): string {
  const isEdit = composerMode === "edit";
  const curModel = form.model || s.settings.default_model || s.models[0] || "gpt-image-2.6-flare";
  const curSize = sizeOptionOf(form.size);
  const recentWithFiles = s.creations.filter((c) => c.local_exists && c.local_path).slice(0, 9);

  const modelPop =
    openPopover === "model"
      ? `
      <div class="composer-popover" data-stop-pop="1">
        ${s.models
          .map(
            (m) => `
            <button type="button" class="pop-option ${curModel === m ? "selected" : ""}" data-action="pick-model" data-value="${esc(m)}">
              <div>
                <div style="font-weight:600">${esc(formatModelLabel(m))}</div>
                <div class="pop-option-desc">${esc(m)}</div>
              </div>
              ${curModel === m ? ICO.check : ""}
            </button>
          `,
          )
          .join("")}
      </div>
    `
      : "";

  const sizePop =
    openPopover === "size"
      ? `
      <div class="composer-popover" data-stop-pop="1">
        ${SIZE_OPTIONS.map(
          (sz) => `
          <button type="button" class="pop-option ${form.size === sz.id ? "selected" : ""}" data-action="pick-size" data-value="${esc(sz.id)}">
            <span style="display:inline-flex;align-items:center;gap:9px">
              <span class="aspect-ico ${sz.icon}"></span>
              <span>
                <div style="font-weight:600">${esc(sz.label)}</div>
                <div class="pop-option-desc">${esc(sz.desc)}</div>
              </span>
            </span>
            ${form.size === sz.id ? ICO.check : ""}
          </button>
        `,
        ).join("")}
      </div>
    `
      : "";

  const countPop =
    openPopover === "count"
      ? `
      <div class="composer-popover" style="min-width:140px" data-stop-pop="1">
        ${[1, 2, 4]
          .map(
            (n) => `
            <button type="button" class="pop-option ${form.count === n ? "selected" : ""}" data-action="pick-count" data-value="${n}">
              <span>生成 ${n} 张</span>
              ${form.count === n ? ICO.check : ""}
            </button>
          `,
          )
          .join("")}
      </div>
    `
      : "";

  const refPickerPop =
    openPopover === "ref-picker"
      ? `
      <div class="composer-popover wide" data-stop-pop="1">
        <div style="font-size:12px;font-weight:600;margin-bottom:6px;color:var(--text-2)">从我的作品选择参考图</div>
        ${
          recentWithFiles.length
            ? `
            <div class="ref-picker-grid">
              ${recentWithFiles
                .map(
                  (cr) => `
                  <button type="button" class="ref-picker-item" data-action="attach-creation-ref" data-id="${esc(cr.id)}" title="${esc(cr.prompt)}">
                    <img data-local-preview="${esc(cr.local_path)}" alt="${esc(cr.prompt)}" />
                  </button>
                `,
                )
                .join("")}
            </div>
          `
            : `<div style="font-size:12px;color:var(--text-3);padding:10px 4px">暂无本地作品，先生成一张或拖入本地图片吧</div>`
        }
      </div>
    `
      : "";

  const showFullTray = isEdit || form.refs.length > 0;

  return `
    <section class="hero-composer-wrap">
      <div class="hero-composer" id="hero-composer">
        <div class="composer-head">
          <div class="composer-head-left">
            <div class="mode-tabs" role="tablist">
              <button type="button" class="mode-tab ${!isEdit ? "active" : ""}" data-action="set-mode" data-value="generate">
                ${ICO.spark}<span>文生图</span>
              </button>
              <button type="button" class="mode-tab ${isEdit ? "active" : ""}" data-action="set-mode" data-value="edit">
                ${ICO.edit}<span>编辑图片${form.refs.length ? ` (${form.refs.length})` : ""}</span>
              </button>
            </div>
            ${
              form.sourceCase
                ? `
                <div class="source-case-pill" title="正在复刻案例 #${form.sourceCase.id}">
                  <span>复刻：#${form.sourceCase.id} ${esc(form.sourceCase.title)}</span>
                  <button type="button" data-action="clear-source-case" title="取消模板标记">×</button>
                </div>
              `
                : ""
            }
            ${
              form.sourceCase?.needs_ref && !form.refs.length
                ? `<span class="ref-hint-badge">该模板建议上传参考图</span>`
                : ""
            }
          </div>

          <div class="composer-head-right">
            <button type="button" class="mini-link-btn" data-action="random-prompt" title="从灵感广场填充一条精选提示词">
              ${ICO.wand}<span>随机灵感</span>
            </button>
            ${
              form.prompt || form.refs.length || form.sourceCase
                ? `<button type="button" class="mini-link-btn" data-action="clear-composer">清空</button>`
                : ""
            }
          </div>
        </div>

        <textarea
          id="prompt-input"
          class="prompt-textarea"
          data-field="prompt"
          placeholder="${
            isEdit
              ? "描述你希望基于参考图做的修改、换装、融合或风格重绘（如：将图 1 的人物置身于雨夜东京街头霓虹氛围中）…"
              : "描述你想生成的画面主体、风格、构图、光线与细节…（点击下方任意别人做好的图片即可一键复刻提示词）"
          }"
        >${esc(form.prompt)}</textarea>

        ${
          showFullTray
            ? `
            <div class="ref-tray-bar">
              <div class="ref-tray-left">
                ${form.refs
                  .map(
                    (r, i) => `
                    <div class="ref-thumb-card" title="${esc(r.name)}">
                      <img ${r.preview ? `src="${r.preview}"` : `data-local-preview="${esc(r.path)}"`} alt="参考图 ${i + 1}" />
                      <span class="ref-idx-badge">图 ${i + 1}</span>
                      <button type="button" class="ref-remove-btn" data-action="remove-ref" data-index="${i}" title="移除">×</button>
                    </div>
                  `,
                  )
                  .join("")}
                ${
                  form.refs.length < 8
                    ? `
                    <button type="button" class="ref-add-tile" data-action="pick-ref-files">
                      ${ICO.plus}
                      <span>添加参考图 (${form.refs.length}/8)</span>
                    </button>
                  `
                    : ""
                }
              </div>
              <div class="ref-tray-actions">
                <div class="pill-anchor">
                  <button type="button" class="btn sm" data-action="toggle-popover" data-value="ref-picker">${ICO.image} 从作品选图</button>
                  ${refPickerPop}
                </div>
              </div>
            </div>
          `
            : `
            <div class="ref-tray-bar compact">
              <div class="ref-hint-inline">
                ${ICO.image}
                <span>想要编辑或参考图生图？可直接拖拽图片到这里、按 ⌘V 粘贴，或</span>
              </div>
              <div class="ref-tray-actions">
                <button type="button" class="btn sm" data-action="pick-ref-files">${ICO.plus} 上传参考图</button>
                <div class="pill-anchor">
                  <button type="button" class="btn sm" data-action="toggle-popover" data-value="ref-picker">从作品选图</button>
                  ${refPickerPop}
                </div>
              </div>
            </div>
          `
        }

        <div class="composer-foot">
          <div class="composer-pills">
            <div class="pill-anchor">
              <button type="button" class="ctrl-pill ${openPopover === "model" ? "open" : ""}" data-action="toggle-popover" data-value="model">
                <span>${esc(formatModelLabel(curModel))}</span>
                ${ICO.chevron}
              </button>
              ${modelPop}
            </div>

            <div class="pill-anchor">
              <button type="button" class="ctrl-pill ${openPopover === "size" ? "open" : ""}" data-action="toggle-popover" data-value="size">
                <span class="aspect-ico ${curSize.icon}"></span>
                <span>${esc(curSize.label)}</span>
                ${ICO.chevron}
              </button>
              ${sizePop}
            </div>

            <div class="pill-anchor">
              <button type="button" class="ctrl-pill ${openPopover === "count" ? "open" : ""}" data-action="toggle-popover" data-value="count">
                <span>${form.count} 张</span>
                ${ICO.chevron}
              </button>
              ${countPop}
            </div>
          </div>

          <div class="composer-submit-row">
            <span class="shortcut-hint">⌘ + Enter</span>
            <button type="button" class="submit-btn" data-action="submit-composer">
              ${isEdit ? ICO.edit : ICO.spark}
              <span>${isEdit ? "开始编辑" : "生成图片"}</span>
            </button>
          </div>
        </div>
      </div>
    </section>
  `;
}

function renderLiveJobsZone(jobs: JobRecord[]): string {
  const running = (jobs || []).filter((j) => j.status === "running");
  if (!running.length) return "";
  return `
    <div class="live-jobs-grid">
      ${running
        .map((j) => {
          const pct = Math.max(18, Math.min(95, Math.round(((j.completed_count + 0.35) / Math.max(1, j.count)) * 100)));
          return `
            <div class="live-job-card">
              <div class="live-job-badge">
                <div class="boot-spinner" style="width:16px;height:16px;border-width:2px;border-color:rgba(255,255,255,0.28);border-top-color:#fff"></div>
                <span>${j.elapsed_seconds != null ? `${j.elapsed_seconds}s` : "运行中"}</span>
              </div>
              <div class="live-job-body">
                <div class="live-job-head">
                  <div class="live-job-title">${esc(j.summary)}</div>
                  <button type="button" class="btn sm danger" data-action="cancel-job" data-id="${esc(j.id)}">中止</button>
                </div>
                <div class="live-job-meta">${esc(formatModelLabel(j.model))} · 已完成 ${j.completed_count}/${j.count} 张</div>
                <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
              </div>
            </div>
          `;
        })
        .join("")}
    </div>
  `;
}

function renderCreationCard(cr: CreationItem, favSet: Set<string>, compact = false): string {
  const isFav = favSet.has(cr.id);
  const cached = localPreviewCache.get(cr.local_path);
  return `
    <article class="g-card">
      <div class="g-stage ${compact ? "compact" : ""}" data-action="open-creation" data-id="${esc(cr.id)}">
        ${
          cr.local_exists
            ? `<img ${cached && cached !== "ERR" ? `src="${cached}"` : `data-local-preview="${esc(cr.local_path)}"`} alt="${esc(cr.prompt)}" />`
            : `<div class="g-placeholder">${ICO.image}<span>本地文件已移动</span></div>`
        }
        <div class="g-top-badges">
          <span class="g-badge ${cr.kind === "edit" ? "kind-edit" : ""}">${cr.kind === "edit" ? "编辑" : "生成"}</span>
          ${cr.final_size ? `<span class="g-badge">${esc(cr.final_size)}</span>` : ""}
        </div>
        <button type="button" class="fav-btn ${isFav ? "active" : ""}" data-action="toggle-fav" data-type="creation" data-id="${esc(cr.id)}" title="${isFav ? "取消收藏" : "收藏"}">
          ${isFav ? ICO.heartFill : ICO.heart}
        </button>
        <div class="g-hover-actions" data-stop-card="1">
          ${
            cr.local_exists
              ? `<button type="button" class="g-act primary" data-action="edit-creation" data-id="${esc(cr.id)}">继续编辑</button>`
              : ""
          }
          <button type="button" class="g-act" data-action="replicate-creation" data-id="${esc(cr.id)}">复刻提示词</button>
        </div>
      </div>
      <div class="g-foot">
        <div class="g-caption" title="${esc(cr.prompt)}">${esc(cr.prompt)}</div>
        <div class="g-meta">
          <span>${esc(formatModelLabel(cr.model))}</span>
          <span>${shortTime(cr.created_at)}</span>
        </div>
      </div>
    </article>
  `;
}

function renderRecentCreationsZone(creations: CreationItem[]): string {
  if (!creations.length || !state) return "";
  const favSet = new Set(state.favorites.creations || []);
  const latest = creations.slice(0, 6);
  return `
    <div class="strip-section">
      <div class="section-bar">
        <div class="section-title-group">
          <h2 class="section-title">最近创作</h2>
          <span class="count-badge">${creations.length}</span>
        </div>
        <button type="button" class="mini-link-btn" data-action="set-view" data-value="creations">查看全部作品 →</button>
      </div>
      <div class="recent-strip-row">
        ${latest.map((cr) => renderCreationCard(cr, favSet, true)).join("")}
      </div>
    </div>
  `;
}

function renderShowcaseCard(c: ShowcaseCase, favSet: Set<string>): string {
  const isFav = favSet.has(String(c.id));
  const stage = showcaseStageMap.get(c.id) ?? 0;
  const cachedUri = showcaseFallbackCache.get(c.id);
  const srcUrl =
    cachedUri && cachedUri !== "ERR"
      ? cachedUri
      : stage === 1
        ? c.image_fallback_url
        : c.image_url;

  return `
    <article class="g-card">
      <div class="g-stage" data-action="open-case" data-id="${c.id}">
        <img src="${esc(srcUrl)}" data-case-id="${c.id}" data-fallback-url="${esc(c.image_fallback_url)}" loading="lazy" alt="${esc(c.title)}" />
        <div class="g-top-badges">
          <span class="g-badge">${esc(c.category_cn)}</span>
          ${c.needs_ref ? `<span class="g-badge ref">需参考图</span>` : ""}
        </div>
        <button type="button" class="fav-btn ${isFav ? "active" : ""}" data-action="toggle-fav" data-type="case" data-id="${c.id}" title="${isFav ? "取消收藏" : "收藏模板"}">
          ${isFav ? ICO.heartFill : ICO.heart}
        </button>
        <div class="g-hover-actions" data-stop-card="1">
          <button type="button" class="g-act primary" data-action="replicate-case" data-id="${c.id}">复刻提示词</button>
          <button type="button" class="g-act" data-action="edit-with-case" data-id="${c.id}">以此图编辑</button>
        </div>
      </div>
      <div class="g-foot">
        <div class="g-title" title="${esc(c.title)}">${esc(c.title)}</div>
        <div class="g-caption" title="${esc(c.prompt)}">${esc(c.prompt_preview)}</div>
        <div class="g-meta">
          <span>${esc(c.source_label || "开源案例")}</span>
          <span>#${c.id}${c.suggested_size !== "auto" ? ` · ${c.suggested_size}` : ""}</span>
        </div>
      </div>
    </article>
  `;
}

function renderShowcaseSection(s: StudioState): string {
  const meta = s.showcase_meta;
  const favSet = new Set(s.favorites.cases || []);
  const cats: CategorySummary[] = meta.categories || [];

  return `
    <section class="strip-section" aria-label="灵感广场">
      <div class="showcase-header">
        <div class="showcase-toolbar">
          <div class="section-title-group">
            <h2 class="section-title">灵感广场 · 开源提示词案例库</h2>
            <span class="count-badge">${showcaseTotal} 条</span>
          </div>

          <div class="showcase-controls">
            <div class="search-box">
              ${ICO.search}
              <input type="text" id="showcase-search-input" value="${esc(showcaseSearch)}" placeholder="搜索提示词、标题、风格或作者…" />
              ${showcaseSearch ? `<button type="button" class="search-clear" data-action="clear-showcase-search" title="清空">×</button>` : ""}
            </div>

            <div class="chip-group">
              <button type="button" class="filter-chip ${!featuredOnly && !editOnly ? "active" : ""}" data-action="set-showcase-chip" data-value="all">全部</button>
              <button type="button" class="filter-chip ${featuredOnly ? "active" : ""}" data-action="set-showcase-chip" data-value="featured">精选 (${meta.featured_count})</button>
              <button type="button" class="filter-chip ${editOnly ? "active" : ""}" data-action="set-showcase-chip" data-value="edit">图生图 (${meta.edit_count})</button>
            </div>

            <button type="button" class="attr-pill" data-action="open-url" data-url="${esc(meta.source_repo)}" title="查看开源提示词仓库">
              <span>awesome-gpt-image-2 · ${esc(meta.license)}</span>
              ${ICO.external}
            </button>
          </div>
        </div>

        <div class="category-bar" role="tablist" aria-label="案例分类">
          <button type="button" class="cat-pill ${activeCategory === "all" ? "active" : ""}" data-action="set-category" data-value="all">
            <span>全部分类</span>
            <span class="cat-count">${meta.total_cases}</span>
          </button>
          ${cats
            .map(
              (cat) => `
              <button type="button" class="cat-pill ${activeCategory === cat.id ? "active" : ""}" data-action="set-category" data-value="${esc(cat.id)}">
                <span>${esc(cat.label_cn)}</span>
                <span class="cat-count">${cat.count}</span>
              </button>
            `,
            )
            .join("")}
        </div>
      </div>

      ${
        showcaseLoading && !showcaseItems.length
          ? `<div class="empty-state"><div class="boot-spinner"></div><p>正在加载提示词案例…</p></div>`
          : showcaseItems.length
            ? `
            <div class="gallery-grid">
              ${showcaseItems.map((c) => renderShowcaseCard(c, favSet)).join("")}
            </div>
            ${
              showcaseHasMore
                ? `
                <div class="load-more-wrap">
                  <button type="button" class="btn" data-action="load-more-showcase" ${showcaseLoading ? "disabled" : ""}>
                    ${showcaseLoading ? "加载中…" : `加载更多案例（已显示 ${showcaseItems.length} / ${showcaseTotal}）`}
                  </button>
                </div>
              `
                : ""
            }
          `
            : `
            <div class="empty-state">
              <h3>没有找到匹配的案例</h3>
              <p>尝试更换搜索关键词或切换到其他分类查看。</p>
              <button type="button" class="btn sm" data-action="reset-showcase-filters">重置筛选</button>
            </div>
          `
      }
    </section>
  `;
}

function renderCreationsView(s: StudioState): string {
  const favSet = new Set(s.favorites.creations || []);
  const q = creationsSearch.trim().toLowerCase();
  const list = q
    ? s.creations.filter((c) => `${c.prompt} ${c.model} ${c.local_path}`.toLowerCase().includes(q))
    : s.creations;

  return `
    <section class="strip-section">
      <div class="showcase-toolbar">
        <div class="section-title-group">
          <h2 class="section-title">我的作品</h2>
          <span class="count-badge">${list.length} 张</span>
        </div>
        <div class="showcase-controls">
          <div class="search-box">
            ${ICO.search}
            <input type="text" id="creations-search-input" value="${esc(creationsSearch)}" placeholder="搜索提示词或模型…" />
            ${creationsSearch ? `<button type="button" class="search-clear" data-action="clear-creations-search">×</button>` : ""}
          </div>
          <button type="button" class="btn sm" data-action="open-folder" data-value="output">${ICO.folder} 打开输出目录</button>
        </div>
      </div>
      ${
        list.length
          ? `<div class="gallery-grid">${list.map((cr) => renderCreationCard(cr, favSet, false)).join("")}</div>`
          : `
          <div class="empty-state">
            <h3>${q ? "没有匹配的作品" : "还没有创作记录"}</h3>
            <p>回到「创作画布」，输入提示词或从灵感广场一键复刻任意模板即可开始生图。</p>
            <button type="button" class="btn primary" data-action="set-view" data-value="canvas">前往创作画布</button>
          </div>
        `
      }
    </section>
  `;
}

function renderFavoritesView(s: StudioState): string {
  const favCreationIds = new Set(s.favorites.creations || []);
  const favCaseIds = new Set(s.favorites.cases || []);
  const favCreations = s.creations.filter((c) => favCreationIds.has(c.id));
  const favCases = showcaseItems.filter((c) => favCaseIds.has(String(c.id)));

  return `
    <div class="canvas-inner">
      <section class="strip-section">
        <div class="section-title-group">
          <h2 class="section-title">收藏的提示词模板</h2>
          <span class="count-badge">${s.favorites.cases.length}</span>
        </div>
        ${
          favCases.length
            ? `<div class="gallery-grid">${favCases.map((c) => renderShowcaseCard(c, favCaseIds)).join("")}</div>`
            : `<div class="empty-state"><h3>暂无收藏模板</h3><p>点击任意灵感卡片右上角的爱心图标，即可收藏优质提示词模板。</p></div>`
        }
      </section>

      <section class="strip-section">
        <div class="section-title-group">
          <h2 class="section-title">收藏的作品</h2>
          <span class="count-badge">${favCreations.length}</span>
        </div>
        ${
          favCreations.length
            ? `<div class="gallery-grid">${favCreations.map((cr) => renderCreationCard(cr, favCreationIds, false)).join("")}</div>`
            : `<div class="empty-state"><h3>暂无收藏作品</h3><p>点击生成作品右上角的爱心即可加入收藏。</p></div>`
        }
      </section>
    </div>
  `;
}

function renderModal(s: StudioState): string {
  if (!modal) return "";

  if (modal.kind === "case" && modal.showcase) {
    const c = modal.showcase;
    const isFav = (s.favorites.cases || []).includes(String(c.id));
    const copied = copiedKey === `case-${c.id}`;
    return `
      <div class="modal-backdrop" data-action="close-modal">
        <div class="detail-modal" data-stop-modal="1">
          <div class="detail-stage">
            <img src="${esc(modal.fullUrl)}" data-case-id="${c.id}" data-fallback-url="${esc(c.image_fallback_url)}" alt="${esc(c.title)}" />
          </div>
          <div class="detail-side">
            <div class="detail-head">
              <h3 class="detail-title">${esc(c.title)}</h3>
              <button type="button" class="icon-btn" data-action="close-modal" title="关闭">${ICO.close}</button>
            </div>
            <div class="tag-row">
              <span class="tag-pill accent">${esc(c.category_cn)}</span>
              ${c.needs_ref ? `<span class="tag-pill warn">需参考图（图生图）</span>` : ""}
              ${c.suggested_size !== "auto" ? `<span class="tag-pill">${esc(c.suggested_size)}</span>` : ""}
              ${(c.styles || []).slice(0, 3).map((st) => `<span class="tag-pill">${esc(st)}</span>`).join("")}
            </div>
            <div class="prompt-box">${esc(c.prompt)}</div>
            <div style="font-size:12px;color:var(--text-3);display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
              <span>案例 #${c.id}${c.source_label ? ` · 作者 ${esc(c.source_label)}` : ""}</span>
              ${
                c.source_url
                  ? `<button type="button" class="mini-link-btn" data-action="open-url" data-url="${esc(c.source_url)}">${ICO.external} 查看原帖</button>`
                  : ""
              }
            </div>
            <div class="detail-actions">
              <button type="button" class="btn primary" data-action="replicate-case" data-id="${c.id}">${ICO.spark} 一键复刻提示词</button>
              <button type="button" class="btn" data-action="edit-with-case" data-id="${c.id}">${ICO.edit} 以此图编辑</button>
              <button type="button" class="btn" data-action="copy-text" data-key="case-${c.id}" data-label="提示词" data-text="${esc(c.prompt)}">
                ${copied ? ICO.check : ICO.copy}<span>${copied ? "已复制" : "复制"}</span>
              </button>
              <button type="button" class="btn" data-action="toggle-fav" data-type="case" data-id="${c.id}">
                ${isFav ? ICO.heartFill : ICO.heart}<span>${isFav ? "已收藏" : "收藏"}</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    `;
  }

  if (modal.kind === "creation" && modal.creation) {
    const cr = modal.creation;
    const isFav = (s.favorites.creations || []).includes(cr.id);
    const copied = copiedKey === `cr-${cr.id}`;
    return `
      <div class="modal-backdrop" data-action="close-modal">
        <div class="detail-modal" data-stop-modal="1">
          <div class="detail-stage">
            ${
              modal.fullUrl
                ? `<img src="${modal.fullUrl}" alt="${esc(cr.prompt)}" />`
                : modal.loading
                  ? `<div class="boot-spinner"></div>`
                  : `<div style="color:#cbd5e1;font-size:13px">${esc(modal.error || "无法加载原图")}</div>`
            }
          </div>
          <div class="detail-side">
            <div class="detail-head">
              <h3 class="detail-title">${cr.kind === "edit" ? "图片编辑作品" : "文生图作品"}</h3>
              <button type="button" class="icon-btn" data-action="close-modal" title="关闭">${ICO.close}</button>
            </div>
            <div class="tag-row">
              <span class="tag-pill accent">${esc(formatModelLabel(cr.model))}</span>
              ${cr.final_size ? `<span class="tag-pill">${esc(cr.final_size)}</span>` : ""}
              ${cr.elapsed_s ? `<span class="tag-pill">${cr.elapsed_s}s</span>` : ""}
              ${cr.reference_images?.length ? `<span class="tag-pill">参考图 ×${cr.reference_images.length}</span>` : ""}
            </div>
            <div class="prompt-box">${esc(cr.prompt)}</div>
            ${
              cr.revised_prompt
                ? `<div class="divider-card"><span class="form-label">模型改写提示词 (Revised Prompt)</span><div style="font-size:12px;color:var(--text-2);white-space:pre-wrap">${esc(cr.revised_prompt)}</div></div>`
                : ""
            }
            <div style="font-size:11.5px;color:var(--text-3);word-break:break-all">${esc(cr.local_path)}</div>
            <div class="detail-actions">
              ${cr.local_exists ? `<button type="button" class="btn primary" data-action="edit-creation" data-id="${esc(cr.id)}">${ICO.edit} 继续编辑此图</button>` : ""}
              <button type="button" class="btn" data-action="replicate-creation" data-id="${esc(cr.id)}">${ICO.spark} 复刻参数</button>
              <button type="button" class="btn" data-action="copy-text" data-key="cr-${esc(cr.id)}" data-label="提示词" data-text="${esc(cr.prompt)}">
                ${copied ? ICO.check : ICO.copy}<span>${copied ? "已复制" : "复制"}</span>
              </button>
              <button type="button" class="btn" data-action="toggle-fav" data-type="creation" data-id="${esc(cr.id)}">
                ${isFav ? ICO.heartFill : ICO.heart}<span>${isFav ? "已收藏" : "收藏"}</span>
              </button>
              ${
                canUpdateContext
                  ? `<button type="button" class="btn" data-action="attach-context" data-text="${esc(`${cr.prompt}\n路径: ${cr.local_path}`)}">引用到对话</button>`
                  : ""
              }
              ${cr.local_exists ? `<button type="button" class="btn" data-action="open-folder" data-value="file_parent" data-path="${esc(cr.local_path)}">${ICO.folder} 访达</button>` : ""}
              <button type="button" class="btn danger" data-action="delete-creation" data-id="${esc(cr.id)}">${ICO.trash} 删除</button>
            </div>
          </div>
        </div>
      </div>
    `;
  }

  return "";
}

function renderDrawer(s: StudioState): string {
  if (!activeDrawer) return "";

  if (activeDrawer === "jobs") {
    return `
      <div class="drawer-backdrop" data-action="close-drawer">
        <div class="drawer-panel" data-stop-drawer="1">
          <div class="drawer-head">
            <h3>任务队列 (${s.jobs.length})</h3>
            <button type="button" class="icon-btn" data-action="close-drawer">${ICO.close}</button>
          </div>
          <div class="drawer-body">
            ${
              s.jobs.length
                ? s.jobs
                    .map(
                      (j) => `
                    <div class="divider-card">
                      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
                        <strong style="font-size:13px">${esc(j.summary)}</strong>
                        <span class="tag-pill ${j.status === "succeeded" ? "accent" : j.status === "failed" ? "warn" : ""}">${esc(j.status)}</span>
                      </div>
                      <div style="font-size:12px;color:var(--text-2)">
                        ${esc(formatModelLabel(j.model))} · ${j.completed_count}/${j.count} 张 · ${j.elapsed_seconds ?? 0}s
                      </div>
                      ${j.error ? `<div style="font-size:12px;color:var(--danger)">${esc(j.error)}</div>` : ""}
                      ${
                        j.status === "running"
                          ? `<button type="button" class="btn sm danger" data-action="cancel-job" data-id="${esc(j.id)}">中止任务</button>`
                          : ""
                      }
                    </div>
                  `,
                    )
                    .join("")
                : `<div style="color:var(--text-3);font-size:13px">暂无生成任务记录</div>`
            }
          </div>
        </div>
      </div>
    `;
  }

  // Settings drawer
  const cfg = s.settings;
  const sourceLabel =
    cfg.api_key_source === "settings"
      ? "已保存在插件设置中"
      : cfg.api_key_source === "zhient_env"
        ? "已从本机 .env 自动继承"
        : cfg.api_key_source === "env"
          ? "来自环境变量"
          : "未配置";

  return `
    <div class="drawer-backdrop" data-action="close-drawer">
      <div class="drawer-panel" data-stop-drawer="1">
        <div class="drawer-head">
          <h3>API 与画布设置</h3>
          <button type="button" class="icon-btn" data-action="close-drawer">${ICO.close}</button>
        </div>
        <div class="drawer-body">
          <div class="divider-card">
            <div class="form-field">
              <label class="form-label">OpenAI 兼容 Base URL</label>
              <input type="text" class="form-input" id="set-base-url" value="${esc(cfg.base_url)}" placeholder="https://api.openai.com/v1" />
              <div class="preset-row">
                <button type="button" class="btn sm" data-action="preset-url" data-url="https://api.openai.com/v1">OpenAI 官方</button>
                <button type="button" class="btn sm" data-action="preset-url" data-url="https://openrouter.ai/api/v1">OpenRouter</button>
              </div>
            </div>

            <div class="form-field">
              <label class="form-label">API Key（${esc(sourceLabel)}${cfg.api_key_masked ? ` · ${esc(cfg.api_key_masked)}` : ""}）</label>
              <input type="password" class="form-input" id="set-api-key" value="" placeholder="${cfg.api_key_configured ? "留空保持当前密钥，或输入新密钥覆盖" : "输入 sk-... 密钥"}" />
            </div>

            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="btn sm primary" data-action="save-settings">保存配置</button>
              <button type="button" class="btn sm" data-action="test-connection">测试连接并刷新模型</button>
            </div>
          </div>

          <div class="divider-card">
            <div class="form-field">
              <label class="form-label">默认生图模型</label>
              <select class="form-select" id="set-default-model">
                ${s.models
                  .map((m) => `<option value="${esc(m)}" ${cfg.default_model === m ? "selected" : ""}>${esc(formatModelLabel(m))} (${esc(m)})</option>`)
                  .join("")}
              </select>
            </div>

            <div class="form-field">
              <label class="form-label">默认画幅尺寸</label>
              <select class="form-select" id="set-default-size">
                ${SIZE_OPTIONS.map((sz) => `<option value="${esc(sz.id)}" ${cfg.default_size === sz.id ? "selected" : ""}>${esc(sz.label)} (${esc(sz.desc)})</option>`).join("")}
              </select>
            </div>

            <div class="form-field">
              <label class="form-label">图片默认输出目录</label>
              <input type="text" class="form-input" id="set-out-dir" value="${esc(cfg.default_out_dir)}" />
            </div>

            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="btn sm primary" data-action="save-settings">保存偏好</button>
              <button type="button" class="btn sm" data-action="open-folder" data-value="output">${ICO.folder} 打开输出目录</button>
            </div>
          </div>

          <div class="divider-card">
            <div class="form-label">灵感广场开源案例库</div>
            <div style="font-size:12px;color:var(--text-2)">
              当前已索引 <strong>${s.showcase_meta.total_cases}</strong> 条案例（${s.showcase_meta.categories.length} 个分类），开源协议：${esc(s.showcase_meta.license)}。
            </div>
            <div style="font-size:11.5px;color:var(--text-3)">上次同步：${shortTime(s.showcase_meta.synced_at)}</div>
            <button type="button" class="btn sm" data-action="sync-showcase">从 GitHub 同步最新案例库</button>
          </div>
        </div>
      </div>
    </div>
  `;
}

function render(): void {
  const root = document.getElementById("root");
  if (!root || !state) return;

  const s = state;
  const setupBanner = !s.settings.api_key_configured
    ? `
      <div class="inline-banner warn">
        <span>尚未配置 GPT Image API Key，可在右侧设置填入 OpenAI 或兼容端点密钥后开始生图。</span>
        <button type="button" class="btn sm" data-action="open-drawer" data-value="settings">立即配置</button>
      </div>
    `
    : "";

  const errHtml = errorBanner
    ? `
      <div class="inline-banner error">
        <span>${esc(errorBanner)}</span>
        <button type="button" class="btn sm" data-action="dismiss-error">关闭</button>
      </div>
    `
    : "";

  let mainBody = "";
  if (mainView === "canvas") {
    mainBody = `
      <div class="canvas-inner">
        ${setupBanner}
        ${errHtml}
        ${renderHeroComposer(s)}
        <div id="live-jobs-zone">${renderLiveJobsZone(s.jobs)}</div>
        <div id="recent-creations-zone">${renderRecentCreationsZone(s.creations)}</div>
        ${renderShowcaseSection(s)}
      </div>
    `;
  } else if (mainView === "creations") {
    mainBody = `<div class="canvas-inner">${errHtml}${renderCreationsView(s)}</div>`;
  } else {
    mainBody = renderFavoritesView(s);
  }

  root.innerHTML = `
    ${renderTopbar(s)}
    <main class="canvas-scroll" id="canvas-scroll">
      ${mainBody}
    </main>
    ${renderModal(s)}
    ${renderDrawer(s)}
  `;

  hydrateImages();
  renderToastOnly();
}

function renderPreservingFocus(): void {
  const active = document.activeElement as (HTMLInputElement | HTMLTextAreaElement) | null;
  const activeId = active?.id || "";
  const selStart = active && "selectionStart" in active ? active.selectionStart : null;
  const selEnd = active && "selectionEnd" in active ? active.selectionEnd : null;
  const scroller = document.getElementById("canvas-scroll");
  const scrollTop = scroller?.scrollTop ?? 0;

  render();

  const newScroller = document.getElementById("canvas-scroll");
  if (newScroller) newScroller.scrollTop = scrollTop;
  if (activeId) {
    const el = document.getElementById(activeId) as (HTMLInputElement | HTMLTextAreaElement) | null;
    if (el) {
      el.focus();
      if (selStart !== null && selEnd !== null && "setSelectionRange" in el) {
        try {
          el.setSelectionRange(selStart, selEnd);
        } catch {
          /* ignore */
        }
      }
    }
  }
}

// ==================== Events ====================

function bindEvents(): void {
  // Global keyboard shortcuts
  window.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      if (modal) {
        modal = null;
        renderPreservingFocus();
      } else if (openPopover) {
        openPopover = null;
        renderPreservingFocus();
      } else if (activeDrawer) {
        activeDrawer = null;
        renderPreservingFocus();
      }
      return;
    }
    if ((ev.metaKey || ev.ctrlKey) && ev.key === "Enter") {
      const target = ev.target as HTMLElement | null;
      if (target?.id === "prompt-input" || mainView === "canvas") {
        ev.preventDefault();
        void submitComposer();
      }
    }
  });

  // Global clipboard paste for reference images
  window.addEventListener("paste", (ev) => {
    const items = Array.from(ev.clipboardData?.items || []);
    const imgItem = items.find((it) => it.type.startsWith("image/"));
    if (!imgItem) return;
    const file = imgItem.getAsFile();
    if (!file) return;
    ev.preventDefault();
    void (async () => {
      const uploaded = await uploadFileBlob(file);
      if (uploaded) attachRef(uploaded);
    })();
  });

  // Drag-and-drop image files onto composer
  document.addEventListener("dragover", (ev) => {
    const composer = (ev.target as HTMLElement | null)?.closest("#hero-composer");
    if (composer) {
      ev.preventDefault();
      composer.classList.add("drag-over");
    }
  });
  document.addEventListener("dragleave", (ev) => {
    const composer = (ev.target as HTMLElement | null)?.closest("#hero-composer");
    if (composer) {
      composer.classList.remove("drag-over");
    }
  });
  document.addEventListener("drop", (ev) => {
    const composer = (ev.target as HTMLElement | null)?.closest("#hero-composer");
    if (!composer) return;
    composer.classList.remove("drag-over");
    const files = Array.from(ev.dataTransfer?.files || []).filter((f) => f.type.startsWith("image/"));
    if (!files.length) return;
    ev.preventDefault();
    void (async () => {
      for (const f of files.slice(0, 8 - form.refs.length)) {
        const uploaded = await uploadFileBlob(f);
        if (uploaded) attachRef(uploaded);
      }
    })();
  });

  // Input listeners
  document.addEventListener("input", (ev) => {
    const target = ev.target as HTMLInputElement | HTMLTextAreaElement;
    if (!target) return;
    if (target.id === "prompt-input") {
      form.prompt = target.value;
    } else if (target.id === "showcase-search-input") {
      showcaseSearch = target.value;
      if (searchDebounce !== null) window.clearTimeout(searchDebounce);
      searchDebounce = window.setTimeout(() => {
        void fetchShowcasePage(false);
      }, 240);
    } else if (target.id === "creations-search-input") {
      creationsSearch = target.value;
      renderPreservingFocus();
    }
  });

  // Delegated clicks
  document.addEventListener("click", (ev) => {
    const rawTarget = ev.target as HTMLElement | null;
    if (!rawTarget) return;

    // Close open popover when clicking outside
    if (openPopover && !rawTarget.closest("[data-stop-pop]") && !rawTarget.closest('[data-action="toggle-popover"]')) {
      openPopover = null;
      renderPreservingFocus();
    }

    const actionEl = rawTarget.closest<HTMLElement>("[data-action]");
    if (!actionEl) return;

    const action = actionEl.dataset.action || "";
    const val = actionEl.dataset.value || "";

    // Prevent clicks on hover card buttons from opening modal
    if (actionEl.closest("[data-stop-card]") && action !== "open-case" && action !== "open-creation") {
      ev.stopPropagation();
    }
    if ((action === "close-modal" || action === "close-drawer") && rawTarget !== actionEl) {
      if (rawTarget.closest("[data-stop-modal]") || rawTarget.closest("[data-stop-drawer]")) return;
    }

    switch (action) {
      case "set-view":
        mainView = (val as MainView) || "canvas";
        openPopover = null;
        if (mainView === "favorites" && state?.favorites.cases.length) {
          // Ensure favorite cases are loaded if not already in current showcaseItems
          void (async () => {
            const missing = state!.favorites.cases.filter((id) => !showcaseItems.some((c) => String(c.id) === id));
            if (missing.length) {
              const res = await callTool<ShowcasePage>("gpt_image_list_showcase", {
                favorites_only: true,
                limit: 100,
              });
              if (res?.ok && res.items?.length) {
                const existingIds = new Set(showcaseItems.map((x) => x.id));
                showcaseItems = [...showcaseItems, ...res.items.filter((x) => !existingIds.has(x.id))];
              }
            }
            renderPreservingFocus();
          })();
        } else {
          renderPreservingFocus();
        }
        break;

      case "toggle-theme":
        applyTheme(themeMode === "dark" ? "light" : "dark", true);
        renderPreservingFocus();
        break;

      case "open-drawer":
        activeDrawer = activeDrawer === val ? null : (val as DrawerKind);
        renderPreservingFocus();
        break;

      case "close-drawer":
        activeDrawer = null;
        renderPreservingFocus();
        break;

      case "close-modal":
        modal = null;
        renderPreservingFocus();
        break;

      case "dismiss-error":
        errorBanner = "";
        renderPreservingFocus();
        break;

      case "set-mode":
        composerMode = val === "edit" ? "edit" : "generate";
        openPopover = null;
        renderPreservingFocus();
        break;

      case "toggle-popover":
        openPopover = openPopover === val ? null : (val as PopoverKind);
        renderPreservingFocus();
        break;

      case "pick-model":
        form.model = val;
        openPopover = null;
        renderPreservingFocus();
        break;

      case "pick-size":
        form.size = val;
        openPopover = null;
        renderPreservingFocus();
        break;

      case "pick-count":
        form.count = Number(val) || 1;
        openPopover = null;
        renderPreservingFocus();
        break;

      case "pick-ref-files":
        pickLocalFiles();
        break;

      case "remove-ref": {
        const idx = Number(actionEl.dataset.index);
        if (!Number.isNaN(idx)) {
          form.refs.splice(idx, 1);
          renderPreservingFocus();
        }
        break;
      }

      case "attach-creation-ref": {
        const cr = state?.creations.find((x) => x.id === (actionEl.dataset.id || ""));
        if (cr?.local_path) {
          const cached = localPreviewCache.get(cr.local_path);
          attachRef({
            path: cr.local_path,
            name: basename(cr.local_path),
            preview: cached && cached !== "ERR" ? cached : undefined,
          });
        }
        break;
      }

      case "clear-source-case":
        form.sourceCase = null;
        renderPreservingFocus();
        break;

      case "clear-composer":
        form.prompt = "";
        form.refs = [];
        form.sourceCase = null;
        composerMode = "generate";
        renderPreservingFocus();
        break;

      case "random-prompt": {
        const pool = showcaseItems.filter((c) => !c.needs_ref);
        const list = pool.length ? pool : showcaseItems;
        if (list.length) {
          const picked = list[starterCursor % list.length];
          starterCursor += 1;
          replicateCaseToComposer(picked, false);
        }
        break;
      }

      case "submit-composer":
        void submitComposer();
        break;

      case "set-category":
        activeCategory = val || "all";
        void fetchShowcasePage(false);
        break;

      case "set-showcase-chip":
        if (val === "featured") {
          featuredOnly = true;
          editOnly = false;
        } else if (val === "edit") {
          editOnly = true;
          featuredOnly = false;
        } else {
          featuredOnly = false;
          editOnly = false;
        }
        void fetchShowcasePage(false);
        break;

      case "clear-showcase-search":
        showcaseSearch = "";
        void fetchShowcasePage(false);
        break;

      case "clear-creations-search":
        creationsSearch = "";
        renderPreservingFocus();
        break;

      case "reset-showcase-filters":
        activeCategory = "all";
        showcaseSearch = "";
        featuredOnly = false;
        editOnly = false;
        void fetchShowcasePage(false);
        break;

      case "load-more-showcase":
        void fetchShowcasePage(true);
        break;

      case "open-case":
        void openCaseDetail(Number(actionEl.dataset.id || 0));
        break;

      case "replicate-case": {
        const cid = Number(actionEl.dataset.id || 0);
        const c = showcaseItems.find((x) => x.id === cid) || (modal?.showcase?.id === cid ? modal.showcase : undefined);
        if (c) replicateCaseToComposer(c, false);
        break;
      }

      case "edit-with-case": {
        const cid = Number(actionEl.dataset.id || 0);
        const c = showcaseItems.find((x) => x.id === cid) || (modal?.showcase?.id === cid ? modal.showcase : undefined);
        if (c) void editUsingShowcaseImage(c);
        break;
      }

      case "open-creation":
        void openCreationDetail(actionEl.dataset.id || "");
        break;

      case "edit-creation": {
        const cr = state?.creations.find((x) => x.id === (actionEl.dataset.id || ""));
        if (cr) editCreation(cr);
        break;
      }

      case "replicate-creation": {
        const cr = state?.creations.find((x) => x.id === (actionEl.dataset.id || ""));
        if (cr) replicateCreation(cr);
        break;
      }

      case "delete-creation": {
        const cid = actionEl.dataset.id || "";
        void (async () => {
          const res = await callTool<{ ok: boolean; creations?: CreationItem[] }>("app_delete_creation", {
            creation_id: cid,
            delete_file: false,
          });
          if (res?.ok && state && res.creations) {
            state.creations = res.creations;
            modal = null;
            showToast("ok", "已从作品列表中移除");
            renderPreservingFocus();
          }
        })();
        break;
      }

      case "toggle-fav": {
        const ttype = actionEl.dataset.type === "creation" ? "creation" : "case";
        const tid = actionEl.dataset.id || "";
        void (async () => {
          const res = await callTool<{ ok: boolean; added?: boolean; favorites?: StudioState["favorites"] }>(
            "app_toggle_favorite",
            { target_type: ttype, target_id: tid },
          );
          if (res?.ok && state && res.favorites) {
            state.favorites = res.favorites;
            showToast("ok", res.added ? "已加入收藏" : "已取消收藏");
            renderPreservingFocus();
          }
        })();
        break;
      }

      case "copy-text":
        void copyText(actionEl.dataset.text || "", actionEl.dataset.label || "内容", actionEl.dataset.key || "");
        break;

      case "attach-context": {
        const text = actionEl.dataset.text || "";
        void app
          .updateModelContext({ content: [{ type: "text", text: `GPT Image 画布素材：\n${text}` }] })
          .then(() => showToast("ok", "已引用到当前对话"))
          .catch(() => showToast("error", "当前视图不支持引用到对话"));
        break;
      }

      case "open-url":
        if (actionEl.dataset.url) void app.openLink({ url: actionEl.dataset.url });
        break;

      case "open-folder":
        void (async () => {
          const res = await callTool<{ ok: boolean }>("app_open_folder", {
            target: val || "output",
            file_path: actionEl.dataset.path || "",
          });
          if (res?.ok) showToast("ok", "已在系统文件夹中打开");
        })();
        break;

      case "cancel-job": {
        const jid = actionEl.dataset.id || "";
        void (async () => {
          const res = await callTool<{ ok: boolean }>("gpt_image_cancel_job", { job_id: jid });
          if (res?.ok) {
            showToast("ok", "已中止任务");
            await pollJobsSilently();
          }
        })();
        break;
      }

      case "preset-url": {
        const el = document.getElementById("set-base-url") as HTMLInputElement | null;
        if (el && actionEl.dataset.url) el.value = actionEl.dataset.url;
        break;
      }

      case "save-settings": {
        const baseUrl = (document.getElementById("set-base-url") as HTMLInputElement | null)?.value.trim() || "";
        const apiKey = (document.getElementById("set-api-key") as HTMLInputElement | null)?.value.trim() || "";
        const defModel = (document.getElementById("set-default-model") as HTMLSelectElement | null)?.value || "";
        const defSize = (document.getElementById("set-default-size") as HTMLSelectElement | null)?.value || "auto";
        const outDir = (document.getElementById("set-out-dir") as HTMLInputElement | null)?.value.trim() || "";

        void (async () => {
          showToast("busy", "正在保存配置…");
          const res = await callTool<{ ok: boolean; state?: StudioState }>("app_update_settings", {
            base_url: baseUrl,
            api_key: apiKey || null,
            default_model: defModel,
            default_size: defSize,
            default_out_dir: outDir,
          });
          clearToast();
          if (res?.ok && res.state) {
            applyState(res.state, false);
          }
        })();
        break;
      }

      case "test-connection":
        void (async () => {
          showToast("busy", "正在测试 API 连接并获取模型…");
          const res = await callTool<{ ok: boolean; state?: StudioState }>("app_test_connection");
          clearToast();
          if (res?.ok && res.state) {
            applyState(res.state, false);
          }
        })();
        break;

      case "sync-showcase":
        void (async () => {
          showToast("busy", "正在同步最新开源提示词案例…");
          const res = await callTool<{ ok: boolean; state?: StudioState }>("app_sync_showcase");
          clearToast();
          if (res?.ok && res.state) {
            applyState(res.state, false);
            await fetchShowcasePage(false);
          }
        })();
        break;
    }
  });
}

// ==================== Bootstrap ====================

async function boot(): Promise<void> {
  loadSavedTheme();
  bindEvents();

  const mockWin = window as unknown as {
    __GPT_IMAGE_MOCK_STATE__?: StudioState;
  };
  if (mockWin.__GPT_IMAGE_MOCK_STATE__) {
    applyState(mockWin.__GPT_IMAGE_MOCK_STATE__, true);
    return;
  }

  // Register handlers BEFORE connect() so no tool notification is missed
  app.ontoolresult = (result) => {
    const sc = (result as { structuredContent?: StudioState }).structuredContent;
    if (sc?.ok && sc.showcase_meta && sc.settings) {
      applyState(sc, !state);
    }
  };

  app.onhostcontextchanged = (ctx) => {
    if (ctx.theme) {
      applyDocumentTheme(ctx.theme);
      if (!userOverrodeTheme) {
        applyTheme(ctx.theme === "dark" ? "dark" : "light", false);
      }
    }
    if (ctx.styles?.variables) {
      applyHostStyleVariables(ctx.styles.variables);
    }
  };

  try {
    await app.connect();
    const hostCtx = app.getHostContext();
    if (hostCtx?.theme) {
      applyDocumentTheme(hostCtx.theme);
      if (!userOverrodeTheme) {
        applyTheme(hostCtx.theme === "dark" ? "dark" : "light", false);
      }
    }
    if (hostCtx?.styles?.variables) {
      applyHostStyleVariables(hostCtx.styles.variables);
    }
    const caps = app.getHostCapabilities();
    canUpdateContext = Boolean(caps?.updateModelContext);
    await refreshState(false);
  } catch (err) {
    const root = document.getElementById("root");
    if (root) {
      root.innerHTML = `
        <div class="boot-screen">
          <div style="font-weight:700;color:var(--danger)">连接 GPT Image 画布服务失败</div>
          <div style="font-size:13px">${esc(err instanceof Error ? err.message : String(err))}</div>
        </div>
      `;
    }
  }
}

void boot();
