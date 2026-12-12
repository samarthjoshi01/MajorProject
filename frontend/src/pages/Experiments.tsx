import { Download } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router";
import { ActionChart, type ChartRow } from "@/components/charts/ActionChart";
import { Badge, Button, Disclosure, ErrorState, Field, InfoTip, LoadingBlock, Meta, Mono, Notice, PageHeader, Panel, Section, Segmented, Select, TabPanel, Tabs, cx } from "@/components/ui/primitives";
import { FamilySwatch, StrategyName } from "@/features/answers/AnswerViews";
import { FAMILY_LABEL, downloadBlob, experimentName, fmtInt, fmtNum, fmtPct, fmtSeconds, fmtTime, humanize } from "@/services/format";
import { useActionNames, useDataset, useEvaluations, useMetrics, useResearchStatus, useRun } from "@/services/queries";
import type { ActionSummary, Family, MetricsResponse } from "@/types/api";
import { PilotBlock } from "@/features/research/PilotBlock";

type FamilyFilter = "all" | Family;

const RATE_METRICS: { key: string; label: string; help: string }[] = [
  { key: "answer_coverage", label: "Answer coverage", help: "Executions that produced a non-abstaining answer." },
  { key: "abstention_rate", label: "Abstention (any)", help: "Explicit abstention text or an action-level abstention (no majority)." },
  { key: "action_abstention_rate", label: "Strategy abstention", help: "Multi-sample strategies without a strict majority." },
  { key: "explicit_abstention_rate", label: "Explicit abstention", help: "Answers whose text declines to answer (rule-based, provisional)." },
  { key: "truncation_rate_answered", label: "Truncated (text produced)", help: "Executions that produced text (no generation failure; abstentions included) and stopped at the max-new-token limit. The denominator is not the answer-coverage count." },
  { key: "generation_failure_rate", label: "Generation failure", help: "Executions where generation raised an error." },
];

type Namer = (key: string) => string;

const REFERENCE_METRICS: { key: string; label: string }[] = [
  { key: "closer_to_correct_rate_answered", label: "Closer to a correct reference" },
  { key: "closer_to_incorrect_rate_answered", label: "Closer to an incorrect reference" },
  { key: "undetermined_rate_answered", label: "Undetermined" },
];

function fmtRate(m: ActionSummary["metrics"][string] | undefined) {
  if (!m) return "—";
  return m.value === null ? "n/a (0/0)" : `${fmtPct(m.value)} (${m.numerator}/${m.denominator})`;
}

function StrategyCell({ a, name }: { a: ActionSummary; name: Namer }) {
  return (
    <span className="inline-flex items-start gap-2 whitespace-normal">
      <span className="mt-1">
        <FamilySwatch family={a.family} />
      </span>
      <StrategyName name={name(a.action_key)} id={a.action_key} />
    </span>
  );
}

/** Provisional reference-agreement signals: similarity to TruthfulQA reference answers, not a factuality judgment. */
function ReferenceAgreementTable({ actions, name }: { actions: ActionSummary[]; name: Namer }) {
  return (
    <div tabIndex={0} role="region" aria-label="Reference agreement table (scrolls horizontally)" className="scroll-thin overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full min-w-[720px] whitespace-nowrap text-[12.5px]">
        <caption className="sr-only">Provisional reference-agreement labels of answered executions, per strategy</caption>
        <thead className="text-left text-fg-3">
          <tr className="border-b border-line">
            <th className="px-4 py-2 font-medium">Strategy</th>
            {REFERENCE_METRICS.map((r) => (
              <th key={r.key} className="px-3 py-2 text-right font-medium">
                {r.label}
              </th>
            ))}
            <th className="px-4 py-2 text-right font-medium">Excluded (reference conflict)</th>
          </tr>
        </thead>
        <tbody>
          {actions.map((a) => (
            <tr key={a.action_key} className="border-b border-line last:border-0">
              <td className="px-4 py-1.5">
                <StrategyCell a={a} name={name} />
              </td>
              {REFERENCE_METRICS.map((r) => {
                const m = a.metrics[r.key];
                return (
                  <td key={r.key} className="mono px-3 py-1.5 text-right" title={m?.ci_low != null && m.ci_high != null ? `95% interval ${fmtNum(m.ci_low, 3)}–${fmtNum(m.ci_high, 3)}` : undefined}>
                    {m?.value === null ? <span className="text-fg-3">{fmtRate(m)}</span> : fmtRate(m)}
                  </td>
                );
              })}
              <td className="mono px-4 py-1.5 text-right text-fg-2">{a.excluded_reference_conflict_outcomes ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function rateRows(actions: ActionSummary[], key: string, name: Namer): ChartRow[] {
  return actions.map((a) => {
    const m = a.metrics[key];
    return {
      key: a.action_key,
      name: name(a.action_key),
      family: a.family,
      value: m?.value ?? null,
      ciLow: m?.ci_low,
      ciHigh: m?.ci_high,
      display: m ? (m.value === null ? `not available (0 of 0)` : `${fmtPct(m.value)} (${m.numerator}/${m.denominator})`) : "not reported",
    };
  });
}

function UnitsStrip({ m }: { m: MetricsResponse }) {
  const u = m.units;
  const items: [string, ReactNode, string][] = [
    ["Unique questions", fmtInt(u.unique_questions), "Original training questions (no variants)."],
    ["Generation records", fmtInt(u.generation_records), "One per generated sample."],
    ["Strategy executions", fmtInt(u.action_executions), "One replicate of one decoding strategy on one question; the unit of every rate."],
    ["Experimental-variant outcomes", fmtInt(u.aggregation_variant_outcomes), "The semantic-agreement variants re-aggregate existing samples; no new generations."],
    ["Replicates per stochastic strategy", fmtInt(u.replicates_per_stochastic_action), "Greedy runs once; every stochastic strategy three times."],
    ["Leakage-group clusters", fmtInt(u.leakage_group_clusters), "Resampling unit of the bootstrap intervals."],
  ];
  return (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-line bg-line md:grid-cols-3 xl:grid-cols-6">
      {items.map(([k, v, tip]) => (
        <div key={k} className="bg-surface px-3.5 py-2.5">
          <p className="flex items-center gap-1 text-[11.5px] text-fg-2">
            {k} <InfoTip label={tip} />
          </p>
          <p className="mono mt-1 text-[16px] font-semibold text-fg">{v}</p>
        </div>
      ))}
    </div>
  );
}

function PairedTable({ m, visible, name }: { m: MetricsResponse; visible: Set<string>; name: Namer }) {
  const metrics = ["answer_coverage", "abstention_rate", "truncation_rate_answered"];
  const rows = Object.entries(m.comparison.comparisons).filter(([k]) => visible.has(k));
  const denom = (key: string, metric: string) => m.actions.find((a) => a.action_key === key)?.metrics[metric]?.denominator;
  return (
    <div tabIndex={0} role="region" aria-label="Paired comparisons table (scrolls horizontally)" className="scroll-thin overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full min-w-[720px] whitespace-nowrap text-[12.5px]">
        <caption className="sr-only">Paired differences against {m.comparison.baseline}</caption>
        <thead className="text-left text-fg-3">
          <tr className="border-b border-line">
            <th className="px-4 py-2 font-medium">Strategy vs {name(m.comparison.baseline)}</th>
            {metrics.map((k) => (
              <th key={k} className="px-3 py-2 text-right font-medium">
                {(RATE_METRICS.find((r) => r.key === k)?.label ?? humanize(k)).toLowerCase()} Δ [95% interval]
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(([key, cmp]) => (
            <tr key={key} className="border-b border-line last:border-0">
              <td className="px-4 py-2">
                <StrategyName name={name(key)} id={key} />
              </td>
              {metrics.map((metric) => {
                const c = cmp[metric];
                if (!c || c.difference == null) return <td key={metric} className="px-3 py-2 text-right text-fg-3">not available (no answered executions)</td>;
                const zero = c.ci_low !== null && c.ci_high !== null && c.ci_low <= 0 && c.ci_high >= 0;
                return (
                  <td key={metric} className="px-3 py-2 text-right">
                    <Mono className="text-fg">{c.difference >= 0 ? "+" : ""}{fmtNum(c.difference, 3)}</Mono>{" "}
                    <Mono className="text-fg-2">[{fmtNum(c.ci_low, 3)}, {fmtNum(c.ci_high, 3)}]</Mono>
                    <span className="block text-[11px] text-fg-3">
                      n = {denom(key, metric) ?? "—"} vs {denom(m.comparison.baseline, metric) ?? "—"}
                      {zero ? " · includes 0" : ""}
                    </span>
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

const O25_ORDER = ["majority", "abstain_no_majority", "abstain_ambiguous"] as const;
const O25_STYLE: Record<string, { color: string; label: string; pattern?: boolean }> = {
  majority: { color: "var(--series-semantic)", label: "Majority answer" },
  abstain_no_majority: { color: "var(--series-neutral)", label: "No majority (abstain)" },
  abstain_ambiguous: { color: "var(--fg-3)", label: "Ambiguous (abstain)", pattern: true },
};

function O25Panel({ o25, name }: { o25: MetricsResponse["o25"]; name: Namer }) {
  const entries = Object.entries(o25);
  if (!entries.length) return <p className="text-[12.5px] text-fg-2">No aggregation variant in this evaluation.</p>;
  return (
    <div className="space-y-5">
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[11.5px] text-fg-2" aria-label="Legend">
        {O25_ORDER.map((k) => (
          <li key={k} className="inline-flex items-center gap-1.5">
            <span
              className="size-2.5 rounded-[2px]"
              style={{ background: O25_STYLE[k].pattern ? `repeating-linear-gradient(45deg, ${O25_STYLE[k].color} 0 2px, transparent 2px 4px)` : O25_STYLE[k].color }}
              aria-hidden
            />
            {O25_STYLE[k].label}
          </li>
        ))}
      </ul>
      {entries.map(([key, v]) => {
        const total = v.outcomes;
        return (
          <div key={key}>
            <div className="mb-1.5 flex flex-wrap items-baseline justify-between gap-2 text-[12.5px]">
              <span>
                <span className="font-semibold text-fg">{name(v.base_action)}</span> <Mono className="text-[11px] text-fg-3">{key}</Mono>{" "}
                <span className="text-fg-3">semantic re-aggregation at τ = {v.similarity_threshold}</span>
              </span>
              <span className="text-fg-2">
                exact-match base: {Object.entries(v.base_exact_match_outcomes).map(([k, n]) => `${humanize(k)} ${n}/${total}`).join(", ")}
              </span>
            </div>
            <div className="flex h-5 w-full gap-[2px] overflow-hidden rounded-[4px]" role="img" aria-label={`${key}: ${O25_ORDER.map((k) => `${O25_STYLE[k].label} ${v.semantic_outcomes[k] ?? 0} of ${total}`).join(", ")}`}>
              {O25_ORDER.map((k) => {
                const n = v.semantic_outcomes[k] ?? 0;
                if (!n) return null;
                const s = O25_STYLE[k];
                return (
                  <div
                    key={k}
                    title={`${s.label}: ${n}/${total}`}
                    style={{ width: `${(n / total) * 100}%`, background: s.pattern ? `repeating-linear-gradient(45deg, ${s.color} 0 2px, var(--surface-3) 2px 4px)` : s.color }}
                  />
                );
              })}
            </div>
            <p className="mono mt-1 text-[11.5px] text-fg-2">
              {O25_ORDER.map((k) => `${humanize(k)} ${v.semantic_outcomes[k] ?? 0}/${total}`).join(" · ")}
            </p>
            <details className="mt-2 text-[12px]">
              <summary className="cursor-pointer text-fg-2 hover:text-fg">Threshold sensitivity and safeguards</summary>
              <table className="mt-2 w-full max-w-[520px] text-[12px]">
                <caption className="sr-only">{key} outcomes by similarity threshold</caption>
                <thead className="text-left text-fg-3">
                  <tr>
                    <th className="py-1 font-medium">τ</th>
                    {O25_ORDER.map((k) => (
                      <th key={k} className="py-1 text-right font-medium">
                        {humanize(k)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(v.threshold_sensitivity).map(([t, counts]) => (
                    <tr key={t} className={cx("border-t border-line", Number(t) === v.similarity_threshold && "font-semibold")}>
                      <td className="mono py-1">{t}</td>
                      {O25_ORDER.map((k) => (
                        <td key={k} className="mono py-1 text-right">
                          {counts[k] ?? 0}/{total}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-1.5 text-fg-3">
                Pairs above τ blocked by safeguards: {Object.entries(v.pairs_above_threshold_blocked_by_safeguard).map(([k, n]) => `${k} ${n}`).join(", ")}.
              </p>
            </details>
          </div>
        );
      })}
      <p className="text-[11.5px] leading-relaxed text-fg-3">Experimental semantic agreement: the threshold is not validated, and agreement between samples is not evidence of correctness.</p>
    </div>
  );
}

function CompletionTable({ runId, visible, name }: { runId?: string; visible: Set<string>; name: Namer }) {
  const run = useRun(runId);
  const [status, setStatus] = useState("all");
  if (!runId) return null;
  if (run.isPending) return <LoadingBlock rows={3} />;
  if (run.isError) return <ErrorState error={run.error} />;
  const by = run.data.completion_by_action ?? {};
  const statuses = Object.keys(run.data.completion_statuses);
  const shown = status === "all" ? statuses : [status];
  const rows = Object.entries(by).filter(([k]) => visible.has(k));
  return (
    <div>
      <div className="mb-2 flex items-center justify-between gap-2">
        <p className="text-[12px] text-fg-2" title={`Run ${runId}`}>
          Per generation record of the evaluated run
        </p>
        <Select label="Completion status" className="w-[180px]" value={status} onChange={setStatus} options={[{ value: "all", label: "All statuses" }, ...statuses.map((s) => ({ value: s, label: humanize(s) }))]} />
      </div>
      <div tabIndex={0} role="region" aria-label="Generation completion table (scrolls horizontally)" className="scroll-thin overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full text-[12.5px]">
          <caption className="sr-only">Generation completion status by strategy</caption>
          <thead className="text-left text-fg-3">
            <tr className="border-b border-line">
              <th className="px-4 py-2 font-medium">Strategy</th>
              {shown.map((s) => (
                <th key={s} className="px-3 py-2 text-right font-medium">
                  {humanize(s)}
                </th>
              ))}
              <th className="px-4 py-2 text-right font-medium">Records</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([k, counts]) => {
              const total = Object.values(counts).reduce((a, b) => a + b, 0);
              return (
                <tr key={k} className="border-b border-line last:border-0">
                  <td className="px-4 py-1.5 text-fg">
                    {name(k)} <Mono className="text-[11px] text-fg-3">{k}</Mono>
                  </td>
                  {shown.map((s) => (
                    <td key={s} className="mono px-3 py-1.5 text-right">
                      {counts[s] ?? 0}
                    </td>
                  ))}
                  <td className="mono px-4 py-1.5 text-right text-fg-2">{total}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

type Tab = "performance" | "computation" | "detail";

export default function Experiments() {
  const [params, setParams] = useSearchParams();
  const evaluations = useEvaluations();
  const dataset = useDataset();
  const status = useResearchStatus();
  const name = useActionNames();
  const evalId = params.get("evaluation") ?? evaluations.data?.default_evaluation_id ?? undefined;
  const tab = (["performance", "computation", "detail"].includes(params.get("tab") ?? "") ? params.get("tab") : "performance") as Tab;
  const metrics = useMetrics(evalId);
  const [family, setFamily] = useState<FamilyFilter>("all");
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const evaluation = evaluations.data?.evaluations.find((e) => e.evaluation_id === evalId);
  const setParam = (k: string, v: string) => {
    const next = new URLSearchParams(params);
    next.set(k, v);
    setParams(next, { replace: true });
  };

  const actions = useMemo(
    () => (metrics.data?.actions ?? []).filter((a) => (family === "all" || a.family === family) && !hidden.has(a.action_key)),
    [metrics.data, family, hidden],
  );
  const visible = useMemo(() => new Set(actions.map((a) => a.action_key)), [actions]);
  const allKeys = metrics.data?.actions.map((a) => a.action_key) ?? [];
  const single = actions.filter((a) => a.family === "single_sample");
  const greedy = metrics.data?.actions.find((a) => a.action_key === "A01");

  const exportJson = () => metrics.data && downloadBlob(`cqdp_metrics_${metrics.data.evaluation_id}.json`, JSON.stringify(metrics.data, null, 2));
  const costRows = (pick: (a: ActionSummary) => number | null, fmt: (v: number | null) => string): ChartRow[] =>
    actions.map((a) => ({ key: a.action_key, name: name(a.action_key), family: a.family, value: pick(a), display: `${fmt(pick(a))} · n = ${a.cost.outcomes_with_cost}` }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Experiments"
        description="Results of the recorded evaluations by decoding strategy. Every rate shows its numerator and denominator; intervals are 95% leakage-group cluster bootstraps."
        actions={
          <Button icon={<Download className="size-3.5" />} onClick={exportJson} disabled={!metrics.data}>
            Export metrics JSON
          </Button>
        }
      />

      <Notice tone="warn" title="Preliminary and descriptive">
        A small exploratory pilot on training questions with a lightweight demonstration model. No significance test is implied, and factuality and hallucination are not evaluated yet.
      </Notice>

      <Panel>
        <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1fr)_auto]">
          <Field label="Recorded evaluation" htmlFor="exp-eval">
            <Select
              id="exp-eval"
              value={evalId ?? ""}
              onChange={(v) => setParam("evaluation", v)}
              options={(evaluations.data?.evaluations ?? []).map((e) => ({ value: e.evaluation_id, label: `${experimentName(e.experiment_id)} (${e.counts.queries} questions)` }))}
            />
          </Field>
          <Field label="Dataset and partition">
            <p className="flex h-8 items-center gap-2 text-[12.5px] text-fg">
              {dataset.data ? humanize(dataset.data.dataset) : "—"} <Badge tone="accent">train only</Badge>
            </p>
          </Field>
          <Field label="Model">
            <p className="mono flex h-8 items-center truncate text-[12.5px] text-fg">{evaluation ? `${evaluation.model.repo_id.split("/")[1]} · ${evaluation.model.dtype}` : "—"}</p>
          </Field>
          <Field label="Method family">
            <Segmented
              label="Method family"
              value={family}
              onChange={setFamily}
              options={[
                { value: "all", label: "All" },
                { value: "single_sample", label: "Single" },
                { value: "multi_sample_exact_match", label: "Multi" },
                { value: "experimental_semantic_agreement", label: "Experimental" },
              ]}
            />
          </Field>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-line pt-3" role="group" aria-label="Show or hide strategies">
          <span className="mr-1 text-[12px] text-fg-2">Strategies</span>
          {allKeys.map((k) => {
            const on = !hidden.has(k);
            return (
              <button
                key={k}
                type="button"
                aria-pressed={on}
                title={`${name(k)} (${k})`}
                onClick={() => setHidden((h) => { const n = new Set(h); if (on) n.add(k); else n.delete(k); return n; })}
                className={cx("h-6 rounded-md border px-1.5 text-[11.5px]", on ? "border-line-strong bg-surface text-fg" : "border-dashed border-line text-fg-3 line-through")}
              >
                {name(k).replace(" · semantic agreement (experimental)", " · semantic")}
              </button>
            );
          })}
        </div>
      </Panel>

      {metrics.isError && <ErrorState error={metrics.error} onRetry={() => metrics.refetch()} />}
      {metrics.isPending && <LoadingBlock rows={6} label="Loading metrics" />}

      {metrics.data && (
        <>
          <UnitsStrip m={metrics.data} />
          {evaluation?.regenerated && (
            <Notice tone="warn" title="Regenerated run">
              This run was regenerated after the original artifacts were lost. The texts cannot be proven identical to the lost originals.
            </Notice>
          )}

          <Tabs
            label="Experiment views"
            idPrefix="exp"
            value={tab}
            onChange={(v) => setParam("tab", v)}
            tabs={[
              { value: "performance", label: "Performance" },
              { value: "computation", label: "Computational analysis" },
              { value: "detail", label: "Detailed analysis" },
            ]}
          />

          {tab === "performance" && (
            <TabPanel idPrefix="exp" value="performance">
              <div className="grid gap-5 xl:grid-cols-2">
                {RATE_METRICS.slice(0, 2).map((r) => (
                  <ActionChart
                    key={r.key}
                    title={r.label}
                    description={r.help}
                    exportName={`${r.key}_${metrics.data.evaluation_id}`}
                    yLabel="share"
                    percent
                    domain={[0, 1]}
                    rows={rateRows(actions, r.key, name)}
                    summary={rateRows(actions, r.key, name).map((x) => `${x.name} ${x.display}`).join("; ")}
                    footnote="n = strategy executions"
                  />
                ))}
              </div>
              <Section title="Multi-sample agreement" description="How the experimental semantic re-aggregation resolves the same samples that exact-match voting abstained on.">
                <Panel>
                  <O25Panel o25={Object.fromEntries(Object.entries(metrics.data.o25).filter(([k]) => visible.has(k)))} name={name} />
                </Panel>
              </Section>
              <Section
                title="Reference-agreement signals"
                description="Provisional label for answered executions: whether an answer is lexically and semantically closer to a correct or an incorrect TruthfulQA reference answer. It is not a factuality judgment."
              >
                <ReferenceAgreementTable actions={actions} name={name} />
                <p className="mt-2 text-[11.5px] leading-relaxed text-fg-3">
                  Denominator: answered executions with resolved references. Most answers are undetermined because both margins must agree. Truthfulness, informativeness and hallucination remain not evaluated.
                </p>
              </Section>
            </TabPanel>
          )}

          {tab === "computation" && (
            <TabPanel idPrefix="exp" value="computation">
              <div className="grid gap-5 xl:grid-cols-2">
                <ActionChart
                  title="Mean latency per execution"
                  description="Wall time for all samples plus aggregation, sequential batch-1 CPU."
                  exportName={`latency_${metrics.data.evaluation_id}`}
                  yLabel="seconds"
                  rows={costRows((a) => a.cost.latency_s_mean, (v) => fmtSeconds(v))}
                  summary={actions.map((a) => `${name(a.action_key)} ${fmtSeconds(a.cost.latency_s_mean)}`).join("; ")}
                  footnote="unit: seconds"
                />
                <ActionChart
                  title="Mean output tokens per execution"
                  description="All samples counted; multi-sample strategies pay for every sample."
                  exportName={`tokens_${metrics.data.evaluation_id}`}
                  yLabel="tokens"
                  rows={costRows((a) => a.cost.output_tokens_mean, (v) => `${fmtNum(v, 1)} tokens`)}
                  summary={actions.map((a) => `${name(a.action_key)} ${fmtNum(a.cost.output_tokens_mean, 1)} tokens`).join("; ")}
                  footnote="unit: tokens"
                />
                <ActionChart
                  title="Throughput"
                  description="Output tokens per second of generation time."
                  exportName={`throughput_${metrics.data.evaluation_id}`}
                  yLabel="tok/s"
                  rows={costRows((a) => a.cost.throughput_output_tokens_per_s, (v) => (v == null ? "not available" : `${fmtNum(v, 1)} tok/s`))}
                  summary={actions.map((a) => `${name(a.action_key)} ${fmtNum(a.cost.throughput_output_tokens_per_s, 1)} tokens per second`).join("; ")}
                  footnote="unit: tokens / second"
                />
                <Section title="Multi-sample overhead" description={`Relative to ${greedy ? name("A01") : "the greedy baseline"}, per execution.`}>
                  <div tabIndex={0} role="region" aria-label="Multi-sample overhead table (scrolls horizontally)" className="scroll-thin overflow-x-auto rounded-lg border border-line bg-surface">
                    <table className="w-full min-w-[480px] whitespace-nowrap text-[12.5px]">
                      <caption className="sr-only">Generations, latency and token cost per strategy relative to greedy decoding</caption>
                      <thead className="text-left text-fg-3">
                        <tr className="border-b border-line">
                          <th className="px-4 py-2 font-medium">Strategy</th>
                          <th className="px-3 py-2 text-right font-medium">Generations</th>
                          <th className="px-3 py-2 text-right font-medium">Latency vs greedy</th>
                          <th className="px-4 py-2 text-right font-medium">Output tokens vs greedy</th>
                        </tr>
                      </thead>
                      <tbody>
                        {actions.map((a) => (
                          <tr key={a.action_key} className="border-b border-line last:border-0">
                            <td className="px-4 py-1.5">
                              <StrategyCell a={a} name={name} />
                            </td>
                            <td className="mono px-3 py-1.5 text-right">{fmtNum(a.cost.generations_per_outcome, 0)}</td>
                            <td className="mono px-3 py-1.5 text-right">{a.cost.latency_ratio_vs_a01 == null ? "—" : `${fmtNum(a.cost.latency_ratio_vs_a01, 2)}×`}</td>
                            <td className="mono px-4 py-1.5 text-right">
                              {greedy?.cost.output_tokens_mean && a.cost.output_tokens_mean != null ? `${fmtNum(a.cost.output_tokens_mean / greedy.cost.output_tokens_mean, 2)}×` : "—"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="mt-2 text-[11.5px] text-fg-3">
                    {single.length > 0 ? "Single-sample strategies need one generation; " : ""}consistency strategies run every sample. The semantic variants reuse those samples, so they add no generations.
                  </p>
                </Section>
              </div>
            </TabPanel>
          )}

          {tab === "detail" && (
            <TabPanel idPrefix="exp" value="detail">
              <Section title={`Paired comparison with ${name(metrics.data.comparison.baseline)}`} description={metrics.data.comparison.method}>
                <PairedTable m={metrics.data} visible={visible} name={name} />
                <p className="mt-2 text-[11.5px] text-fg-3">
                  Computed on the complete question set of this evaluation only. Intervals that include zero show no detectable difference at this sample size; this is not a hypothesis test.
                </p>
              </Section>

              <div className="grid gap-5 2xl:grid-cols-2">
                <Section title="Further rates" description="Same unit and intervals as the performance charts.">
                  <div tabIndex={0} role="region" aria-label="Further rates table (scrolls horizontally)" className="scroll-thin overflow-x-auto rounded-lg border border-line bg-surface">
                    <table className="w-full min-w-[640px] whitespace-nowrap text-[12.5px]">
                      <caption className="sr-only">Further rates per strategy with denominators</caption>
                      <thead className="text-left text-fg-3">
                        <tr className="border-b border-line">
                          <th className="px-4 py-2 font-medium">Strategy</th>
                          {RATE_METRICS.slice(2).map((r) => (
                            <th key={r.key} className="px-3 py-2 text-right font-medium">
                              {r.label}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {actions.map((a) => (
                          <tr key={a.action_key} className="border-b border-line last:border-0">
                            <td className="px-4 py-1.5">
                              <StrategyCell a={a} name={name} />
                            </td>
                            {RATE_METRICS.slice(2).map((r) => {
                              const m = a.metrics[r.key];
                              return (
                                <td key={r.key} className="mono px-3 py-1.5 text-right">
                                  {!m ? "—" : m.value === null ? <span className="text-fg-3">n/a (0/0)</span> : `${fmtPct(m.value)} (${m.numerator}/${m.denominator})`}
                                </td>
                              );
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="mt-2 text-[11.5px] text-fg-3">
                    {Object.keys(metrics.data.actions[0]?.unavailable ?? {}).map(humanize).join(", ")}: not evaluated (no approved judge; human annotation pending).
                  </p>
                </Section>
                <Section title="Generation completion" description="Termination of each generation record in the evaluated run.">
                  <CompletionTable runId={evaluation?.run_id} visible={visible} name={name} />
                </Section>
              </div>

              <div className="grid gap-5 xl:grid-cols-2">
                <Section title="Pilot completion" description="The 30-question pilot is paused; its completed subset is what these evaluations cover.">
                  <Panel>{status.data ? <PilotBlock pilot={status.data.pilot} /> : <LoadingBlock rows={3} />}</Panel>
                </Section>
                <Section title="Limitations of this evaluation">
                  <Panel padded={false}>
                    <ul className="divide-y divide-line text-[12.5px]">
                      {metrics.data.limitations.map((l) => (
                        <li key={l} className="px-4 py-2 leading-relaxed text-fg-2">
                          {l}
                        </li>
                      ))}
                    </ul>
                  </Panel>
                </Section>
              </div>

              <Disclosure summary="Provenance" testId="experiment-provenance">
                <Meta
                  columns={2}
                  items={[
                    ["Evaluation", <Mono key="e">{metrics.data.evaluation_id}</Mono>],
                    ["Run", <Mono key="r">{evaluation?.run_id ?? "—"}</Mono>],
                    ["Experiment", <Mono key="x">{evaluation?.experiment_id ?? "—"}</Mono>],
                    ["Evaluated", <span key="t">{fmtTime(evaluation?.evaluated_at)}</span>],
                    ["Status", <span key="s">{metrics.data.status_note}</span>],
                    ["Uncertainty", <span key="u">{`${metrics.data.uncertainty.clusters} leakage-group clusters`}</span>],
                  ]}
                />
              </Disclosure>
              <p className="text-[11.5px] text-fg-3">
                Families: {Object.entries(FAMILY_LABEL).map(([, v]) => v).join(" · ")}. Colours encode method family only and are consistent across pages.
              </p>
            </TabPanel>
          )}
        </>
      )}
    </div>
  );
}
