/** Display formatting only; no research quantity is computed here. */

export const fmtInt = (n: number | null | undefined) =>
  n === null || n === undefined ? "—" : n.toLocaleString("en-US");

export const fmtNum = (n: number | null | undefined, digits = 2) =>
  n === null || n === undefined || Number.isNaN(n) ? "—" : n.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });

export const fmtPct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined ? "—" : `${(v * 100).toFixed(digits)}%`;

export const fmtSeconds = (s: number | null | undefined) =>
  s === null || s === undefined ? "—" : s < 1 ? `${(s * 1000).toFixed(0)} ms` : `${s.toFixed(2)} s`;

export const shortHash = (h: string | null | undefined, n = 12) => (h ? h.slice(0, n) : "—");

export const fmtTime = (iso: string | null | undefined) => {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
};

export const fmtDate = (iso: string | null | undefined) => {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
};

export const humanize = (s: string | null | undefined) => (s ? s.replace(/_/g, " ") : "—");

export function actionParams(a: { strategy: string; temperature?: number | null; top_p?: number | null; min_p?: number | null; samples?: number; base_action?: string }): string {
  if (a.strategy === "greedy") return "do_sample=false";
  if (a.strategy === "consistency") return `${a.samples} × ${a.base_action}`;
  const parts = [`T=${a.temperature}`];
  if (a.top_p != null && a.top_p < 1) parts.push(`p=${a.top_p}`);
  if (a.min_p != null) parts.push(`min_p=${a.min_p}`);
  return parts.join(" · ");
}

export const STRATEGY_LABEL: Record<string, string> = {
  greedy: "Greedy",
  temperature: "Temperature",
  top_p: "Top-p",
  min_p: "Min-p",
  consistency: "Consistency",
};

export const FAMILY_LABEL: Record<string, string> = {
  single_sample: "Single sample",
  multi_sample_exact_match: "Multi-sample · exact match",
  experimental_semantic_agreement: "Multi-sample · semantic (experimental)",
};

export const FAMILY_COLOR: Record<string, string> = {
  single_sample: "var(--series-single)",
  multi_sample_exact_match: "var(--series-multi)",
  experimental_semantic_agreement: "var(--series-semantic)",
};

export function downloadBlob(name: string, content: string, type = "application/json") {
  const blob = new Blob([content], { type });
  const href = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = href;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(href);
}

type ActionLike = { action_id?: string; strategy: string; temperature?: number | null; top_p?: number | null; min_p?: number | null; samples?: number };

const SAMPLE_WORD: Record<number, string> = { 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven" };

/** Readable decoding-strategy name derived from the action's parameters (the ID stays secondary). */
export function actionName(a: ActionLike): string {
  switch (a.strategy) {
    case "greedy":
      return "Greedy";
    case "temperature":
      return a.temperature == null ? "Temperature" : `Temperature ${a.temperature.toFixed(1)}`;
    case "top_p":
      return a.top_p == null ? "Top-P" : `Top-P ${a.top_p.toFixed(2)}`;
    case "min_p":
      return a.min_p == null ? "Min-P" : `Min-P ${a.min_p.toFixed(2)}`;
    case "consistency":
      return a.samples ? `${SAMPLE_WORD[a.samples] ?? a.samples}-sample consistency` : "Multi-sample consistency";
    default:
      return a.action_id ?? a.strategy;
  }
}

/** Name for an action key; experimental aggregation variants (e.g. A09-SA1) are named after their base. */
export function actionNameFromKey(key: string, byId: Map<string, ActionLike>): string {
  const [base, variant] = key.split("-");
  const action = byId.get(base);
  if (!action) return key;
  const name = actionName(action);
  return variant ? `${name} · semantic agreement (experimental)` : name;
}

/** Readable names for recorded experiments; the experiment ID stays available in technical details. */
export const EXPERIMENT_LABEL: Record<string, string> = {
  "phase4-pilot-completed-qwen05-v1": "Pilot evaluation · completed questions",
  "phase3-smoke-qwen05-v1": "Smoke run · regenerated outputs",
  "phase4-pilot-qwen05-v1": "30-question pilot · paused",
};

export const experimentName = (id: string) => EXPERIMENT_LABEL[id] ?? humanize(id);
