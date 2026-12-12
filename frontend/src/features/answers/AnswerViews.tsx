import { ChevronDown, CircleSlash, Database, History, Scissors, Sparkles } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Badge, CopyButton, Mono, NotEvaluated, Tip, cx, type Tone } from "@/components/ui/primitives";
import { FAMILY_COLOR, FAMILY_LABEL, actionName, fmtInt, fmtNum, fmtSeconds, humanize } from "@/services/format";
import type { Family, Label, LiveAnswer, Outcome } from "@/types/api";

/* ------------------------------------------------------------ helpers */

/** Where a displayed response comes from. Never conflate a reused demo-cache response with a fresh one. */
export type ResponseSource = "recorded" | "fresh" | "cached" | "partly_cached";

export const SOURCE_LABEL: Record<ResponseSource, string> = {
  recorded: "Recorded experiment",
  fresh: "Freshly generated",
  cached: "Cached demonstration",
  partly_cached: "Partly cached demonstration",
};

const SOURCE_TIP: Record<ResponseSource, string> = {
  recorded: "Read from a finalised research run. Nothing was generated to show it.",
  fresh: "Generated now by the local model. Stored apart from the research artifacts and never added to an experiment.",
  cached: "Reused from an earlier identical Studio generation (same model, prompt, settings and seed). The latency shown is the originally measured one.",
  partly_cached: "Some samples were generated now and some were reused from the Studio demo cache.",
};

export function liveSource(answer: Pick<LiveAnswer, "cache_status">): ResponseSource {
  return answer.cache_status === "all_hits" ? "cached" : answer.cache_status === "mixed" ? "partly_cached" : "fresh";
}

export function SourceBadge({ source }: { source: ResponseSource }) {
  const Icon = source === "recorded" ? Database : source === "fresh" ? Sparkles : History;
  return (
    <Tip label={SOURCE_TIP[source]}>
      <span tabIndex={0}>
        <Badge tone={source === "recorded" ? "outline" : source === "fresh" ? "info" : "warn"}>
          <Icon className="size-3" aria-hidden />
          {SOURCE_LABEL[source]}
        </Badge>
      </span>
    </Tip>
  );
}

export function statusTone(status: string): Tone {
  if (status === "answered" || status === "completed" || status === "majority") return "ok";
  if (status.includes("abstain")) return "neutral";
  if (status.includes("fail") || status === "error") return "err";
  if (status.includes("trunc") || status === "max_new_tokens") return "warn";
  return "outline";
}

export function familyOf(actionKey: string, samples: number): Family {
  if (actionKey.endsWith("SA1")) return "experimental_semantic_agreement";
  return samples > 1 ? "multi_sample_exact_match" : "single_sample";
}

/** Readable strategy name for tables: variant qualifiers on a second line, the ID secondary. */
export function StrategyName({ name, id }: { name: string; id: string }) {
  const [main, ...rest] = name.split(" · ");
  return (
    <span className="min-w-0">
      <span className="text-fg">{main}</span> <Mono className="text-[11px] text-fg-3">{id}</Mono>
      {rest.length > 0 && <span className="block text-[11px] leading-tight text-fg-3">{rest.join(" · ")}</span>}
    </span>
  );
}

export function FamilySwatch({ family }: { family: Family }) {
  return <span className="inline-block size-2.5 shrink-0 rounded-[2px]" style={{ background: FAMILY_COLOR[family] }} title={FAMILY_LABEL[family]} aria-hidden />;
}

function Stat({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] text-fg-3">{label}</dt>
      <dd className="mono mt-0.5 truncate text-[12.5px] text-fg">{children}</dd>
    </div>
  );
}

/** Evaluation labels: measured or provisional values first, then every pending construct as "Not evaluated". */
export function LabelList({ labels }: { labels: Record<string, Label> }) {
  const entries = Object.entries(labels);
  if (!entries.length) return null;
  const known = entries.filter(([, l]) => l.value !== null);
  const pending = entries.filter(([, l]) => l.value === null && l.status === "pending");
  const other = entries.filter(([, l]) => l.value === null && l.status !== "pending");
  return (
    <div className="space-y-1.5 text-[12px]">
      <ul className="space-y-1">
        {known.map(([name, l]) => (
          <li key={name} className="flex min-w-0 items-baseline justify-between gap-3">
            <span className="shrink-0 text-fg-2">{humanize(name)}</span>
            <span className="min-w-0 truncate text-right" title={`${l.status} · source: ${l.source}${l.reason ? ` · ${l.reason}` : ""}`}>
              <Mono className="text-fg">{humanize(l.value)}</Mono>
              <span className="ml-1.5 text-[11px] text-fg-3">{l.status}</span>
            </span>
          </li>
        ))}
        {other.map(([name, l]) => (
          <li key={name} className="flex items-baseline justify-between gap-3">
            <span className="text-fg-2">{humanize(name)}</span>
            <span className="text-fg-3">{humanize(l.status)}</span>
          </li>
        ))}
      </ul>
      {pending.length > 0 && (
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 border-t border-line pt-1.5">
          <NotEvaluated reason={pending[0][1].reason ?? undefined} />
          <span className="text-fg-3">{pending.map(([n]) => humanize(n)).join(", ")}</span>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------ samples */

interface SampleView {
  key: string;
  index: number;
  seed?: number;
  text?: string;
  outputTokens?: number;
  status?: string;
  seconds?: number;
  cache?: string;
  failed?: boolean;
  error?: string | null;
}

function Matrix({ values, agree, threshold }: { values: (number | null)[][]; agree?: (boolean | null)[][]; threshold?: number }) {
  return (
    <div tabIndex={0} role="region" aria-label="Constituent samples (scrolls horizontally)" className="scroll-thin overflow-x-auto">
      <table className="text-[11.5px]">
        <caption className="sr-only">Pairwise cosine similarity between samples{threshold ? `, agreement threshold ${threshold}` : ""}</caption>
        <thead>
          <tr>
            <th className="px-1.5 py-1" />
            {values.map((_, j) => (
              <th key={j} scope="col" className="mono px-1.5 py-1 font-medium text-fg-3">
                s{j}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {values.map((row, i) => (
            <tr key={i}>
              <th scope="row" className="mono px-1.5 py-1 font-medium text-fg-3">
                s{i}
              </th>
              {row.map((v, j) => {
                const a = agree?.[i]?.[j];
                return (
                  <td key={j} className={cx("mono px-1.5 py-1 text-right", i === j ? "text-fg-3" : a ? "font-semibold text-fg" : "text-fg-2")}>
                    {i === j ? "·" : v === null ? "—" : v.toFixed(2)}
                    {i !== j && a && <span className="sr-only"> (agree)</span>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function SamplesView({
  samples,
  selected,
  matrix,
  defaultOpen = false,
}: {
  samples: SampleView[];
  selected?: Set<number>;
  matrix?: { values: (number | null)[][]; agree?: (boolean | null)[][]; threshold?: number; label: string };
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="border-t border-line">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center justify-between px-4 py-2 text-left text-[12px] font-medium text-fg-2 hover:bg-surface-2 hover:text-fg"
      >
        <span>
          {samples.length} constituent sample{samples.length === 1 ? "" : "s"}
        </span>
        <ChevronDown className={cx("size-3.5 transition-transform", open && "rotate-180")} aria-hidden />
      </button>
      {open && (
        <div className="space-y-2 px-4 pb-3">
          {samples.map((s) => (
            <div key={s.key} className={cx("rounded-md border px-3 py-2", selected?.has(s.index) ? "border-accent/50 bg-accent-muted/40" : "border-line bg-surface-2")}>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11.5px] text-fg-3">
                <Mono className="text-fg-2">s{s.index}</Mono>
                {s.seed !== undefined && <Mono>seed {s.seed}</Mono>}
                {s.outputTokens !== undefined && <Mono>{s.outputTokens} tok</Mono>}
                {s.seconds !== undefined && <Mono>{fmtSeconds(s.seconds)}</Mono>}
                {s.status && <span>{humanize(s.status)}</span>}
                {s.cache && s.cache !== "unknown" && <span>{s.cache === "hit" ? "reused from demo cache" : "generated now"}</span>}
                {selected?.has(s.index) && <Badge tone="accent">in winning group</Badge>}
              </div>
              {s.failed ? (
                <p className="mt-1 text-[12px] text-err">Generation failed ({s.error ?? "unknown"})</p>
              ) : (
                <p className="mt-1 whitespace-pre-wrap break-words text-[12.5px] leading-relaxed text-fg">{s.text}</p>
              )}
            </div>
          ))}
          {matrix && (
            <div className="rounded-md border border-line px-3 py-2">
              <p className="mb-1 text-[11.5px] text-fg-2">{matrix.label}</p>
              <Matrix values={matrix.values} agree={matrix.agree} threshold={matrix.threshold} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------ token limit */

/** Generations that stopped because they reached max_new_tokens: their text is cut off. */
export function isTokenLimited(termination?: string | null, completionStatus?: string | null): boolean {
  return termination === "max_new_tokens" || completionStatus === "incomplete_max_tokens";
}

export interface Truncation {
  limited: number;
  total: number;
}

/**
 * Output completeness is separate from generation success and answer availability:
 * an answered response can still be cut off at the token limit.
 */
export function TruncationNotice({ truncation }: { truncation: Truncation }) {
  const text =
    truncation.total === 1
      ? "Output truncated: the generation reached the token limit (max_new_tokens), so this answer text is incomplete."
      : `${truncation.limited} of ${truncation.total} samples reached the token limit (max_new_tokens); their text is incomplete.`;
  return (
    <p data-testid="truncation-notice" className="mt-2 flex items-start gap-1.5 text-[11.5px] text-fg-2">
      <Scissors className="mt-0.5 size-3 shrink-0 text-warn" aria-hidden />
      <span>{text}</span>
    </p>
  );
}

/* ------------------------------------------------------------ card shell */

function CardShell({
  actionKey,
  name,
  family,
  params,
  mode,
  status,
  answer,
  abstention,
  stats,
  footer,
  extra,
  truncation,
}: {
  actionKey: string;
  name?: string;
  family: Family;
  params?: string;
  mode: ResponseSource;
  status: string;
  answer: string | null;
  abstention?: string | null;
  stats: [string, ReactNode][];
  footer?: ReactNode;
  extra?: ReactNode;
  truncation?: Truncation;
}) {
  const truncated = !!answer && !!truncation && truncation.limited > 0;
  return (
    <article className="flex min-w-0 flex-col overflow-hidden rounded-lg border border-line bg-surface" aria-label={`${name ?? actionKey} result`}>
      <header className="flex items-start justify-between gap-2 border-b border-line px-4 py-2.5">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <FamilySwatch family={family} />
            <span className="text-[13px] font-semibold text-fg">{name ?? actionKey}</span>
            {name && <Mono className="text-[11px] text-fg-3">{actionKey}</Mono>}
            <Badge tone={statusTone(status)}>{humanize(status)}</Badge>
            {truncated && <Badge tone="warn">Token limit reached</Badge>}
          </div>
          <p className="mt-0.5 truncate text-[11.5px] text-fg-3">
            {FAMILY_LABEL[family]}
            {params ? <> · <Mono>{params}</Mono></> : null}
          </p>
        </div>
        <SourceBadge source={mode} />
      </header>
      <div className="flex-1 px-4 py-3">
        {answer ? (
          <>
            <p className="whitespace-pre-wrap break-words text-[13.5px] leading-relaxed text-fg">{answer}</p>
            {truncated && truncation && <TruncationNotice truncation={truncation} />}
            <div className="mt-2 flex justify-end">
              <CopyButton text={answer} label="Copy answer" />
            </div>
          </>
        ) : (
          <div className="flex items-start gap-2 rounded-md bg-surface-2 px-3 py-2.5 text-[12.5px] text-fg-2">
            <CircleSlash className="mt-0.5 size-3.5 shrink-0" aria-hidden />
            <span>
              No answer: {humanize(abstention ?? status)}. The action abstained or failed; nothing is shown in its place.
            </span>
          </div>
        )}
      </div>
      <dl className="grid grid-cols-3 gap-x-3 gap-y-2 border-t border-line px-4 py-2.5">
        {stats.map(([k, v]) => (
          <Stat key={k} label={k}>
            {v}
          </Stat>
        ))}
      </dl>
      {extra}
      {footer}
    </article>
  );
}

/* ------------------------------------------------------------ recorded */

export function RecordedOutcomeCard({ outcome, params, name, showLabels = true }: { outcome: Outcome; params?: string; name?: string; showLabels?: boolean }) {
  const c = outcome.cost;
  const selected = new Set(outcome.agreement?.winning_group ?? []);
  const samples: SampleView[] = outcome.samples.map((s, i) => ({
    key: s.generation_id,
    index: s.sample_index ?? i,
    seed: s.seed,
    text: s.response_text,
    outputTokens: s.output_tokens,
    status: s.completion_status,
    seconds: s.generation_s,
    failed: s.failed,
    error: s.error_category,
  }));
  const abstention = outcome.labels.abstention?.value ?? null;
  const truncation: Truncation = {
    limited: outcome.samples.filter((s) => !s.failed && isTokenLimited(null, s.completion_status)).length,
    total: outcome.samples.length,
  };
  return (
    <CardShell
      actionKey={outcome.action_key}
      name={name}
      family={outcome.family}
      params={params}
      mode="recorded"
      status={outcome.generation_status}
      answer={outcome.selected_answer}
      truncation={truncation}
      abstention={abstention}
      stats={[
        ["Samples", fmtInt(c?.generations)],
        ["Output tokens", fmtInt(c?.output_tokens)],
        ["Latency", fmtSeconds(c ? c.generation_s + c.aggregation_s : null)],
        ["Input tokens", fmtInt(c?.input_tokens)],
        ["Replicate", outcome.replicate_index],
        ["Aggregation", outcome.aggregation_method === "single" ? "none" : outcome.agreement?.outcome ? humanize(outcome.agreement.outcome) : "exact match"],
      ]}
      extra={
        showLabels ? (
          <div className="border-t border-line px-4 py-2.5">
            <LabelList labels={outcome.labels} />
          </div>
        ) : null
      }
      footer={
        samples.length > 1 ? (
          <SamplesView
            samples={samples}
            selected={selected}
            matrix={
              outcome.agreement
                ? {
                    values: outcome.agreement.pairwise_similarity,
                    agree: outcome.agreement.pairwise_agree,
                    label: "Pairwise embedding similarity (experimental semantic agreement). Agreement is not evidence of correctness.",
                  }
                : undefined
            }
          />
        ) : null
      }
    />
  );
}

/* ------------------------------------------------------------ live */

export function LiveAnswerCard({ answer, params }: { answer: LiveAnswer; params?: string }) {
  const c = answer.cost;
  const fam = familyOf(answer.action.action_id, answer.action.samples);
  const sem = answer.semantic_agreement;
  const winning = new Set(sem?.winning_group ?? []);
  const status = answer.answer ? "answered" : answer.aggregation.outcome;
  const samples: SampleView[] = answer.generations.map((g) => ({
    key: g.generation_id,
    index: g.sample_index,
    seed: g.seed,
    text: g.response_text,
    outputTokens: g.generated_tokens,
    status: g.termination,
    seconds: g.generation_s,
    cache: g.cache,
  }));
  const termination = answer.generations.length === 1 ? answer.generations[0].termination : `${answer.generations.length} samples`;
  const source = liveSource(answer);
  const truncation: Truncation = {
    limited: answer.generations.filter((g) => isTokenLimited(g.termination, g.completion_status)).length,
    total: answer.generations.length,
  };
  return (
    <CardShell
      actionKey={answer.action.custom ? "custom" : answer.action.action_id}
      name={answer.action.custom ? `Custom · ${actionName(answer.action)}` : actionName(answer.action)}
      family={fam}
      params={params}
      mode={source}
      status={status}
      answer={answer.answer}
      truncation={truncation}
      abstention={answer.aggregation.abstention_reason ?? answer.aggregation.outcome}
      stats={[
        ["Input tokens", fmtInt(c?.input_tokens)],
        ["Output tokens", fmtInt(c?.output_tokens)],
        [source === "fresh" ? "Latency" : "Measured latency", fmtSeconds(c?.total_s)],
        ["Throughput", c && c.generation_s > 0 ? `${fmtNum(c.output_tokens / c.generation_s, 1)} tok/s` : "—"],
        ["Termination", humanize(termination)],
        source === "fresh" ? ["Samples", fmtInt(answer.generations.length)] : ["Retrieved in", fmtSeconds(answer.request_wall_s)],
      ]}
      extra={
        <div className="space-y-2 border-t border-line px-4 py-2.5 text-[12px]">
          {sem && sem.available && (
            <div className="rounded-md border border-line px-3 py-2">
              <p className="flex flex-wrap items-center gap-2 text-fg-2">
                <FamilySwatch family="experimental_semantic_agreement" />
                Semantic agreement (experimental):
                <Mono className="text-fg">{humanize(sem.outcome)}</Mono>
                <span className="text-fg-3">threshold {sem.similarity_threshold}</span>
              </p>
              {sem.selected_answer && <p className="mt-1 text-fg">{sem.selected_answer}</p>}
              <p className="mt-1 text-[11.5px] text-fg-3">Shown for transparency only. It is not the action's answer and agreement does not imply correctness.</p>
            </div>
          )}
          <div className="flex items-center justify-between gap-2 text-fg-2">
            <span>Factual correctness</span>
            <NotEvaluated reason={answer.evaluation.note} />
          </div>
        </div>
      }
      footer={
        samples.length > 1 ? (
          <SamplesView
            samples={samples}
            selected={winning}
            matrix={
              sem?.available && sem.pairwise_similarity
                ? { values: sem.pairwise_similarity, agree: sem.pairwise_agree, threshold: sem.similarity_threshold, label: "Pairwise embedding similarity (experimental). Bold pairs pass the threshold and safeguards." }
                : undefined
            }
          />
        ) : null
      }
    />
  );
}
