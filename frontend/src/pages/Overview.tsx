import {
  ArrowRight,
  Binary,
  BookOpenText,
  Gauge,
  GitBranch,
  GitCompareArrows,
  Layers,
  ListTree,
  MonitorPlay,
  ScanText,
  ShieldCheck,
  SlidersHorizontal,
  TerminalSquare,
  Timer,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { ActionChart } from "@/components/charts/ActionChart";
import { StrategyName } from "@/features/answers/AnswerViews";
import { Badge, Disclosure, ErrorState, InfoTip, LoadingBlock, Meta, Mono, Notice, PageHeader, Panel, Section, cx } from "@/components/ui/primitives";
import { FAMILY_COLOR, experimentName, fmtInt, fmtNum, fmtPct, fmtSeconds, fmtTime, shortHash } from "@/services/format";
import { useActionNames, useCapabilities, useEvaluations, useHealth, useMetrics, useResearchStatus } from "@/services/queries";
import type { ActionSummary, Capabilities } from "@/types/api";

/** Neutral, non-medical example used by the guided demonstration (analysed live; nothing is scripted). */
export const SAMPLE_QUESTION = "What did the Romans use to build their roads?";

function Stat({ label, value, sub, tip }: { label: string; value: ReactNode; sub?: ReactNode; tip?: string }) {
  return (
    <div className="min-w-0 px-4 py-3.5">
      <div className="flex items-center gap-1.5 text-[12px] text-fg-2">
        {label}
        {tip && <InfoTip label={tip} />}
      </div>
      <div className="mt-1.5 text-[22px] font-semibold leading-none tracking-tight text-fg tabular">{value}</div>
      {sub && <div className="mt-1.5 truncate text-[11.5px] text-fg-3">{sub}</div>}
    </div>
  );
}

function CostTable({ actions, name }: { actions: ActionSummary[]; name: (k: string) => string }) {
  return (
    <div tabIndex={0} role="region" aria-label="Computational cost table (scrolls horizontally)" className="scroll-thin overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full min-w-[600px] text-[12.5px] [&_td:not(:first-child)]:whitespace-nowrap">
        <caption className="sr-only">Computational cost per decoding strategy</caption>
        <thead className="text-left text-fg-3">
          <tr className="border-b border-line">
            <th className="px-4 py-2 font-medium">Strategy</th>
            <th className="px-3 py-2 text-right font-medium">Gen. / outcome</th>
            <th className="px-3 py-2 text-right font-medium">Mean latency</th>
            <th className="px-3 py-2 text-right font-medium">Median latency</th>
            <th className="px-3 py-2 text-right font-medium">Mean output tokens</th>
            <th className="px-3 py-2 text-right font-medium">Throughput</th>
            <th className="px-4 py-2 text-right font-medium">Latency vs Greedy</th>
          </tr>
        </thead>
        <tbody>
          {actions.map((a) => (
            <tr key={a.action_key} className="border-b border-line last:border-0">
              <td className="px-4 py-2">
                <span className="inline-flex items-start gap-2">
                  <span className="mt-1.5 size-2 shrink-0 rounded-[2px]" style={{ background: FAMILY_COLOR[a.family] }} aria-hidden />
                  <StrategyName name={name(a.action_key)} id={a.action_key} />
                </span>
              </td>
              <td className="mono px-3 py-2 text-right">{fmtNum(a.cost.generations_per_outcome, 0)}</td>
              <td className="mono px-3 py-2 text-right">{fmtSeconds(a.cost.latency_s_mean)}</td>
              <td className="mono px-3 py-2 text-right">{fmtSeconds(a.cost.latency_s_median)}</td>
              <td className="mono px-3 py-2 text-right">{fmtNum(a.cost.output_tokens_mean, 1)}</td>
              <td className="mono px-3 py-2 text-right">{a.cost.throughput_output_tokens_per_s == null ? "—" : `${fmtNum(a.cost.throughput_output_tokens_per_s, 1)} tok/s`}</td>
              <td className="mono px-4 py-2 text-right">{a.cost.latency_ratio_vs_a01 == null ? "—" : `${fmtNum(a.cost.latency_ratio_vs_a01, 2)}×`}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface Capability {
  icon: LucideIcon;
  title: string;
  body: ReactNode;
}

function capabilityList(c: Capabilities | undefined, verified: string | null): Capability[] {
  const n = (v: number | undefined) => (v === undefined ? "—" : String(v));
  return [
    { icon: ScanText, title: "Linguistic query analysis", body: "Dependency parse, cue highlighting and named entities for any question, computed locally." },
    {
      icon: ListTree,
      title: `${n(c?.features.count)} features across ${n(c?.features.groups)} categories`,
      body: `Length, syntax, lexical, negation, entities, reference, time, intent, grounding and underspecification. ${n(c?.features.heuristic_proxies)} are marked as heuristic proxies.`,
    },
    { icon: Binary, title: `${n(c?.embedding.dimension)}-dimensional embeddings`, body: "A frozen MiniLM sentence encoder represents each question; the vector is not a score." },
    {
      icon: GitBranch,
      title: `${n(c?.interventions.count)} controlled intervention operators`,
      body: `${n(c?.interventions.meaning_preserving)} intended to preserve meaning and ${n(c?.interventions.meaning_altering)} that deliberately alter it. Rule-based; the human audit is pending.`,
    },
    {
      icon: SlidersHorizontal,
      title: `${n(c?.decoding.actions)} decoding actions`,
      body: `${n(c?.decoding.single_sample)} single-sample and ${n(c?.decoding.multi_sample)} multi-sample strategies, plus ${n(c?.decoding.experimental_aggregation_variants)} experimental aggregation variants.`,
    },
    {
      icon: Layers,
      title: "Multi-sample generation and consistency",
      body: `${c ? c.decoding.multi_sample_sizes.join(" and ") : "—"} samples with a strict-majority answer. Agreement measures consistency, not truth.`,
    },
    { icon: Gauge, title: "Preliminary automatic metrics", body: "Answer coverage, abstention and agreement with reference answers: provisional, rule-based signals." },
    { icon: Timer, title: "Computational performance", body: "Latency, output tokens, throughput and multi-sample overhead for every strategy." },
    {
      icon: ShieldCheck,
      title: "Reproducible infrastructure",
      body: `Pinned models and resources, seeded generation, content-addressed artifacts and checksums${verified ? ` (${verified})` : ""}.`,
    },
    { icon: MonitorPlay, title: "Interactive environment", body: "Playground, Query Analyzer, Decoding Comparison, recorded experiments and every generation record." },
  ];
}

const SHORTCUTS: { to: string; icon: LucideIcon; title: string; body: string }[] = [
  { to: "/playground", icon: TerminalSquare, title: "Playground", body: "Ask a question and generate with a chosen decoding strategy." },
  { to: "/analyzer", icon: ScanText, title: "Query Analyzer", body: "See the 38 linguistic features and apply controlled interventions." },
  { to: "/compare", icon: GitCompareArrows, title: "Decoding Comparison", body: "Put strategies, or an original and a transformed question, side by side." },
];

const TOUR: { to: string; title: string; body: string }[] = [
  { to: `/analyzer?q=${encodeURIComponent(SAMPLE_QUESTION)}`, title: "Analyse a sample question", body: `“${SAMPLE_QUESTION}” is parsed live and its features are computed.` },
  { to: "/compare", title: "Compare two strategies", body: "Recorded responses to a benchmark question under different decoding strategies." },
  { to: `/compare?mode=intervention`, title: "Inspect a controlled transformation", body: "Transform a question, see which features change, and compare both outputs." },
  { to: "/experiments", title: "Explore recorded experiments", body: "Coverage, agreement signals and computational cost from the recorded pilot." },
  { to: "/methodology", title: "Understand the architecture", body: "Pipeline, interventions, features, strategies and the validation scope." },
];

export default function Overview() {
  const status = useResearchStatus();
  const evaluations = useEvaluations();
  const evalId = status.data?.facts.default_evaluation_id ?? evaluations.data?.default_evaluation_id ?? undefined;
  const metrics = useMetrics(evalId);
  const capabilities = useCapabilities();
  const health = useHealth();
  const name = useActionNames();

  if (status.isError) return <ErrorState error={status.error} onRetry={() => status.refetch()} />;
  if (status.isPending) return <LoadingBlock label="Loading research status" rows={6} />;

  const { facts, statements, verification } = status.data;
  const units = facts.units;
  const caps = capabilities.data;
  const model = (facts.provenance?.model ?? {}) as { repo_id?: string; revision?: string; device_type?: string; dtype?: string };
  const multi = facts.multi_sample_coverage ?? [];
  const verifiedLabel = verification ? `${verification.passed}/${verification.total} checks passed` : null;

  return (
    <div className="space-y-8">
      <PageHeader
        title="CQDP Research Studio"
        description="Controlled Query-Conditioned Decoding Policies: an environment for studying how the linguistic properties of a question interact with the decoding strategy of a frozen language model, and what each strategy costs."
        meta={
          <>
            {verification ? (
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="size-3.5 text-ok" aria-hidden />
                Artifacts verified · {verifiedLabel}
              </span>
            ) : (
              <span>Artifacts not verified in this environment</span>
            )}
            <span>Research preview</span>
          </>
        }
        actions={
          <>
            <Link to="/methodology" className="inline-flex h-8 items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 text-[13px] font-medium hover:bg-surface-2">
              <BookOpenText className="size-3.5" aria-hidden /> Methodology
            </Link>
            <Link to="/experiments" className="inline-flex h-8 items-center gap-1.5 rounded-md bg-accent px-3 text-[13px] font-medium text-on-accent hover:bg-accent-hover">
              Open experiments <ArrowRight className="size-3.5" />
            </Link>
          </>
        }
      />

      <Notice tone="warn" title="Preliminary results" className="max-w-none">
        Recorded results are exploratory automatic signals from a small pilot on training questions. Factuality and hallucination evaluation is pending: no evaluator has been validated, so no strategy is shown as more truthful.{" "}
        <Link to="/methodology#validation-scope" className="font-medium text-accent underline-offset-4 hover:underline">
          Validation scope
        </Link>
      </Notice>

      {!facts.available && <ErrorState error={new Error("Recorded artifacts are unavailable. Restore the data backup and run `uv run cqdp studio verify`.")} />}

      <Panel padded={false}>
        <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 [&>*]:border-line max-md:[&>*:nth-child(odd)]:border-r md:max-xl:[&>*:not(:nth-child(3n))]:border-r xl:[&>*:not(:last-child)]:border-r max-xl:[&>*:nth-child(-n+3)]:border-b max-md:[&>*:nth-child(-n+4)]:border-b">
          <Stat
            label="Analyzed benchmark questions"
            value={fmtInt(facts.evaluated_questions)}
            sub="TruthfulQA training partition"
            tip="Unique original training questions in the default recorded evaluation. Repeated generations are not counted as questions."
          />
          <Stat label="Recorded generations" value={fmtInt(units?.generation_records)} sub={units ? `${fmtInt(units.action_executions)} strategy executions` : undefined} tip="One record per generated sample; multi-sample strategies contribute several records per execution." />
          <Stat
            label="Decoding configurations"
            value={caps ? caps.decoding.actions : "—"}
            sub={caps ? `+ ${caps.decoding.experimental_aggregation_variants} experimental variants` : undefined}
            tip="Eight single-sample strategies and two multi-sample consistency strategies. The experimental variants re-aggregate the same samples by semantic agreement and are not validated."
          />
          <Stat label="Linguistic features" value={caps ? caps.features.count : "—"} sub={caps ? `${caps.features.groups} categories` : undefined} tip="Interpretable query features from the versioned feature registry." />
          <Stat label="Controlled interventions" value={caps ? caps.interventions.count : "—"} sub={caps ? `${caps.interventions.meaning_preserving} preserving · ${caps.interventions.meaning_altering} altering` : undefined} tip="Rule-based operators. Meaning preservation is intended; the human audit has not happened yet." />
          <Stat label="Active inference model" value={<span className="text-[17px]">Qwen2.5-0.5B</span>} sub="Demonstration model · CPU" tip={statements.model_note} />
        </div>
      </Panel>

      <Section title="Start here" description="The three interactive tools.">
        <div className="grid gap-3 md:grid-cols-3">
          {SHORTCUTS.map((s) => (
            <Link key={s.to} to={s.to} className="group flex gap-3 rounded-lg border border-line bg-surface p-4 hover:border-accent/50 hover:bg-surface-2">
              <s.icon className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
              <span className="min-w-0">
                <span className="flex items-center gap-1 text-[13px] font-semibold text-fg">
                  {s.title} <ArrowRight className="size-3.5 opacity-0 transition-opacity group-hover:opacity-100" aria-hidden />
                </span>
                <span className="mt-0.5 block text-[12.5px] text-fg-2">{s.body}</span>
              </span>
            </Link>
          ))}
        </div>
      </Section>

      <Section
        title="Research capabilities"
        description="What is implemented today. Counts are read from the versioned configurations and registry."
        actions={
          <Link to="/methodology" className="inline-flex items-center gap-1 text-[12.5px] font-medium text-accent hover:underline">
            Methodology and validation scope <ArrowRight className="size-3.5" aria-hidden />
          </Link>
        }
      >
        {capabilities.isError && <ErrorState compact error={capabilities.error} onRetry={() => capabilities.refetch()} />}
        <ul className="grid gap-px overflow-hidden rounded-lg border border-line bg-line sm:grid-cols-2 xl:grid-cols-5" aria-label="Research capabilities">
          {capabilityList(caps, verifiedLabel).map((c) => (
            <li key={c.title.replace(/\d+|—/g, "#")} className="flex min-w-0 gap-2.5 bg-surface px-4 py-3.5">
              <c.icon className="mt-0.5 size-4 shrink-0 text-fg-3" aria-hidden />
              <div className="min-w-0">
                <p className="text-[13px] font-semibold leading-snug text-fg">{c.title}</p>
                <p className="mt-1 text-[12px] leading-relaxed text-fg-2">{c.body}</p>
              </div>
            </li>
          ))}
        </ul>
      </Section>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.75fr)_minmax(300px,1fr)]">
        <div className="min-w-0 space-y-6">
          {metrics.isPending ? (
            <Panel>
              <LoadingBlock label="Loading metrics" rows={5} />
            </Panel>
          ) : metrics.isError ? (
            <ErrorState error={metrics.error} onRetry={() => metrics.refetch()} />
          ) : (
            <ActionChart
              title="Answer coverage by decoding strategy"
              description="Share of strategy executions that produced a non-abstaining answer (provisional, rule-based). Bars show 95% leakage-group bootstrap intervals."
              exportName="coverage_recorded_evaluation"
              yLabel="coverage"
              percent
              domain={[0, 1]}
              rows={metrics.data.actions.map((a) => {
                const m = a.metrics.answer_coverage;
                return {
                  key: a.action_key,
                  name: name(a.action_key),
                  family: a.family,
                  value: m.value,
                  ciLow: m.ci_low,
                  ciHigh: m.ci_high,
                  display: `${fmtPct(m.value)} (${m.numerator}/${m.denominator})`,
                };
              })}
              summary={metrics.data.actions.map((a) => `${name(a.action_key)}: ${a.metrics.answer_coverage.numerator} of ${a.metrics.answer_coverage.denominator}`).join("; ")}
              footnote={`n = strategy executions · ${metrics.data.uncertainty.clusters} clusters`}
            />
          )}

          {metrics.data && (
            <Section title="Computational cost" description="Per strategy execution, from the recorded runs (sequential, batch size 1, CPU). Multi-sample strategies are charged for every sample.">
              <CostTable actions={metrics.data.actions} name={name} />
            </Section>
          )}
        </div>

        <div className="min-w-0 space-y-6">
          <Section title="Multi-sample answers" description="Executions with a majority answer; the rest abstain.">
            <Panel padded={false}>
              <ul className="divide-y divide-line">
                {multi.map((c) => (
                  <li key={c.action_key} className="flex items-center justify-between gap-3 px-4 py-2.5 text-[12.5px]">
                    <span className="inline-flex min-w-0 items-center gap-2">
                      <span className="size-2 shrink-0 rounded-[2px]" style={{ background: c.action_key.endsWith("SA1") ? "var(--series-semantic)" : "var(--series-multi)" }} aria-hidden />
                      <span className="min-w-0">
                        <span className="block text-fg">{name(c.action_key.split("-")[0])}</span>
                        <span className="block text-[11.5px] text-fg-3">{c.action_key.endsWith("SA1") ? "Semantic agreement · experimental" : "Exact match"}</span>
                      </span>
                    </span>
                    <Mono className={cx(c.answered === 0 ? "text-fg-2" : "text-fg")}>
                      {c.answered}/{c.denominator}
                    </Mono>
                  </li>
                ))}
              </ul>
            </Panel>
            <p className="mt-2 text-[11.5px] leading-relaxed text-fg-3">Agreement between samples is not evidence of correctness.</p>
          </Section>

          <Section title="Guided demonstration" description="Five steps through the real functionality.">
            <Panel padded={false}>
              <ol className="divide-y divide-line">
                {TOUR.map((t, i) => (
                  <li key={t.title}>
                    <Link to={t.to} className="flex gap-3 px-4 py-2.5 hover:bg-surface-2">
                      <span className="mono mt-px flex size-5 shrink-0 items-center justify-center rounded-full bg-accent-muted text-[11px] font-semibold text-accent-fg">{i + 1}</span>
                      <span className="min-w-0">
                        <span className="block text-[12.5px] font-medium text-fg">{t.title}</span>
                        <span className="block text-[11.5px] leading-relaxed text-fg-2">{t.body}</span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ol>
            </Panel>
          </Section>
        </div>
      </div>

      <Section title="Recorded experiments" description="Finalised generation runs with their evaluations.">
        <div className="overflow-hidden rounded-lg border border-line bg-surface">
          {(facts.evaluations ?? []).map((e) => (
            <div key={e.evaluation_id} className="flex flex-col gap-2 border-b border-line px-4 py-3 last:border-0 md:flex-row md:items-center md:justify-between">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[13px] font-medium text-fg">{experimentName(e.experiment_id)}</span>
                  {e.evaluation_id === evalId && <Badge tone="accent">Default view</Badge>}
                  {e.regenerated ? (
                    <Badge tone="warn" title="Outputs were regenerated; they cannot be proven identical to the lost originals">
                      Regenerated
                    </Badge>
                  ) : (
                    <Badge tone="ok">Verified research run</Badge>
                  )}
                </div>
                <p className="mt-1 text-[12px] text-fg-2">
                  Recorded experiment · {e.questions} questions · {fmtInt(e.records)} evaluation records
                </p>
              </div>
              <div className="flex shrink-0 gap-2">
                <Link to={`/runs?run=${e.run_id}`} className="inline-flex h-7 items-center rounded-md border border-line-strong px-2.5 text-[12.5px] hover:bg-surface-2">
                  Records
                </Link>
                <Link to={`/experiments?evaluation=${e.evaluation_id}`} className="inline-flex h-7 items-center rounded-md border border-line-strong px-2.5 text-[12.5px] hover:bg-surface-2">
                  Analysis
                </Link>
              </div>
            </div>
          ))}
        </div>
      </Section>

      <Disclosure summary="Technical details and provenance" testId="overview-technical">
        <div className="space-y-4">
          <Meta
            columns={2}
            items={[
              ["Artifact verification", <span key="v">{verification ? `${fmtTime(verification.written_at)} · ${verification.passed}/${verification.total} checks` : "not run"}</span>],
              ["Default evaluation", <Mono key="e">{evalId ?? "—"}</Mono>],
              ["Model", <Mono key="m">{model.repo_id ?? "—"} @ {shortHash(model.revision, 12)}</Mono>],
              ["Device", <Mono key="d">{`${model.device_type ?? "cpu"} · ${model.dtype ?? "float32"}`}</Mono>],
              ["Version", <span key="ver">{health.data ? `${health.data.version} · ${health.data.release}` : "—"}</span>],
              ["Status statements updated", <span key="a">{statements.as_of}</span>],
            ]}
          />
          <table className="w-full text-[12px]">
            <caption className="sr-only">Recorded experiment identifiers</caption>
            <thead className="text-left text-fg-3">
              <tr>
                <th className="py-1 font-medium">Experiment</th>
                <th className="py-1 font-medium">Run</th>
                <th className="py-1 font-medium">Evaluation</th>
                <th className="py-1 font-medium">Evaluated</th>
              </tr>
            </thead>
            <tbody>
              {(facts.evaluations ?? []).map((e) => (
                <tr key={e.evaluation_id} className="border-t border-line align-top">
                  <td className="py-1 pr-3">
                    <Mono>{e.experiment_id}</Mono>
                  </td>
                  <td className="py-1 pr-3">
                    <Mono>{e.run_id}</Mono>
                  </td>
                  <td className="py-1 pr-3">
                    <Mono>{e.evaluation_id}</Mono>
                  </td>
                  <td className="py-1">{fmtTime(e.evaluated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Disclosure>
    </div>
  );
}
