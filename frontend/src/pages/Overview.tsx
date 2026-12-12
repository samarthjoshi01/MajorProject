import { ArrowRight, CircleSlash } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { ActionChart } from "@/components/charts/ActionChart";
import { Badge, ErrorState, InfoTip, LoadingBlock, Mono, Notice, PageHeader, Panel, Progress, Section, cx } from "@/components/ui/primitives";
import { FAMILY_COLOR, fmtInt, fmtNum, fmtPct, fmtSeconds, fmtTime, humanize, shortHash } from "@/services/format";
import { useActions, useEvaluations, useMetrics, useResearchStatus } from "@/services/queries";
import type { ActionSummary, Pilot } from "@/types/api";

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

export function PilotBlock({ pilot }: { pilot: Pilot }) {
  if (!pilot.available) {
    return (
      <Notice tone="warn" title="Pilot progress not verified">
        {pilot.reason}
      </Notice>
    );
  }
  const planned = pilot.planned ?? 0;
  const done = pilot.completed ?? 0;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <p className="text-[13px] text-fg">
          <Mono className="text-[18px] font-semibold">{fmtInt(done)}</Mono>
          <span className="text-fg-2"> / {fmtInt(planned)} generations</span>
        </p>
        <Badge tone="warn">Paused</Badge>
      </div>
      <div className="mt-2.5">
        <Progress value={done} total={planned} label="Pilot generations completed" />
      </div>
      <dl className="mt-3 grid grid-cols-3 gap-2 text-[12px]">
        {[
          ["Complete", pilot.queries_complete],
          ["Partial", pilot.queries_partial],
          ["Not started", pilot.queries_untouched],
        ].map(([k, v]) => (
          <div key={k as string} className="rounded-md bg-surface-2 px-2.5 py-2">
            <dt className="text-fg-3">{k}</dt>
            <dd className="mono mt-0.5 text-fg">
              {v} <span className="text-fg-3">/ {pilot.queries} q</span>
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-2.5 text-[11.5px] leading-relaxed text-fg-3">
        <Mono>{pilot.run_id}</Mono> · {pilot.generations_per_query} generations per question · verified {fmtTime(pilot.verified_at)}{pilot.carried_forward ? " on a machine with the model files and re-checked against this plan and cache" : ""}. Deferred by the project owner; the Studio never resumes it.
      </p>
    </div>
  );
}

function CostTable({ actions }: { actions: ActionSummary[] }) {
  return (
    <div tabIndex={0} role="region" aria-label="Computational cost table (scrolls horizontally)" className="scroll-thin overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full min-w-[560px] text-[12.5px] [&_td]:whitespace-nowrap">
        <caption className="sr-only">Computational cost per action outcome</caption>
        <thead className="text-left text-fg-3">
          <tr className="border-b border-line">
            <th className="px-4 py-2 font-medium">Action</th>
            <th className="px-3 py-2 text-right font-medium">Gen. / outcome</th>
            <th className="px-3 py-2 text-right font-medium">Mean latency</th>
            <th className="px-3 py-2 text-right font-medium">Median latency</th>
            <th className="px-3 py-2 text-right font-medium">Mean output tokens</th>
            <th className="px-3 py-2 text-right font-medium">Throughput</th>
            <th className="px-4 py-2 text-right font-medium">Latency vs A01</th>
          </tr>
        </thead>
        <tbody>
          {actions.map((a) => (
            <tr key={a.action_key} className="border-b border-line last:border-0">
              <td className="px-4 py-2">
                <span className="inline-flex items-center gap-2">
                  <span className="size-2 rounded-[2px]" style={{ background: FAMILY_COLOR[a.family] }} aria-hidden />
                  <Mono className="text-fg">{a.action_key}</Mono>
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

export default function Overview() {
  const status = useResearchStatus();
  const evaluations = useEvaluations();
  const evalId = status.data?.facts.default_evaluation_id ?? evaluations.data?.default_evaluation_id ?? undefined;
  const metrics = useMetrics(evalId);
  const actions = useActions();

  if (status.isError) return <ErrorState error={status.error} onRetry={() => status.refetch()} />;
  if (status.isPending) return <LoadingBlock label="Loading research status" rows={6} />;

  const { facts, pilot, statements, verification } = status.data;
  const units = facts.units;
  const smoke = facts.questions_also_in_other_evaluations;
  const extra = facts.questions_only_in_default;
  const coreCount = actions.data?.actions.length;
  const variants = actions.data?.aggregation_variants.length ?? 0;
  const model = (facts.provenance?.model ?? {}) as { repo_id?: string; revision?: string; device_type?: string; dtype?: string };
  const multi = facts.multi_sample_coverage ?? [];

  return (
    <div className="space-y-8">
      <PageHeader
        title="Research overview"
        description="What the CQDP pipeline can show today, read from verified Phase 3 generation runs and Phase 4 evaluations. All results are exploratory, training-only and descriptive."
        meta={
          <>
            {verification ? (
              <span>
                Artifacts verified {fmtTime(verification.written_at)} · <Mono>{verification.passed}/{verification.total}</Mono> checks passed
              </span>
            ) : (
              <span>Artifacts not verified in this environment</span>
            )}
            {evalId && (
              <span>
                Default evaluation <Mono>{evalId}</Mono>
              </span>
            )}
          </>
        }
        actions={
          <>
            <Link to="/runs" className="inline-flex h-8 items-center rounded-md border border-line-strong bg-surface px-3 text-[13px] font-medium hover:bg-surface-2">
              Explore runs
            </Link>
            <Link to="/experiments" className="inline-flex h-8 items-center gap-1.5 rounded-md bg-accent px-3 text-[13px] font-medium text-on-accent hover:bg-accent-hover">
              Open experiments <ArrowRight className="size-3.5" />
            </Link>
          </>
        }
      />

      {!facts.available && <ErrorState error={new Error("Recorded artifacts are unavailable. Restore the Phase 4 backup and run `uv run cqdp studio verify`.")} />}

      <Panel padded={false}>
        <div className="grid grid-cols-2 divide-line md:grid-cols-3 xl:grid-cols-6 [&>*]:border-line max-md:[&>*:nth-child(odd)]:border-r md:max-xl:[&>*:not(:nth-child(3n))]:border-r xl:[&>*:not(:last-child)]:border-r max-xl:[&>*:nth-child(-n+3)]:border-b max-md:[&>*:nth-child(-n+4)]:border-b">
          <Stat
            label="Evaluated questions"
            value={fmtInt(facts.evaluated_questions)}
            sub={smoke !== undefined ? `${smoke} smoke + ${extra} further pilot` : undefined}
            tip="Unique original training questions in the default evaluation. Repeated generations are not counted as questions."
          />
          <Stat label="Generation records" value={fmtInt(units?.generation_records)} sub={units ? `${fmtInt(units.action_executions)} action executions` : undefined} tip="One record per generated sample; multi-sample actions contribute several records per execution." />
          <Stat label="Decoding actions" value={coreCount ?? "—"} sub={`+ ${variants} experimental variants`} tip="A01–A08 single-sample, A09–A10 multi-sample consistency. A09-SA1 and A10-SA1 re-aggregate the same samples (experimental, O25)." />
          <Stat label="Active model" value={<span className="text-[17px]">Qwen2.5-0.5B</span>} sub={`${model.device_type ?? "cpu"} · ${model.dtype ?? "float32"} · @${shortHash(model.revision, 7)}`} tip={statements.model_note} />
          <Stat label="Pilot progress" value={pilot.available ? <span className="tabular-nums">{fmtInt(pilot.completed)}<span className="text-fg-3"> / {fmtInt(pilot.planned)}</span></span> : "—"} sub={pilot.available ? "paused · not resumed" : "not verified"} />
          <Stat
            label="Factuality"
            value={
              <span className="inline-flex items-center gap-1.5 text-[17px] text-fg-2">
                <CircleSlash className="size-4" aria-hidden /> Not evaluated
              </span>
            }
            sub="no approved judge yet"
            tip="Truthfulness, hallucination, informativeness and factual correctness are pending: no judge is approved and human annotation is deferred until after Phase 4.5."
          />
        </div>
      </Panel>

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
              title="Answer coverage by action"
              description="Share of action executions that produced a non-abstaining answer (provisional, rule-based). Bars show 95% leakage-group bootstrap intervals."
              exportName={`coverage_${metrics.data.evaluation_id}`}
              yLabel="coverage"
              percent
              domain={[0, 1]}
              rows={metrics.data.actions.map((a) => {
                const m = a.metrics.answer_coverage;
                return {
                  key: a.action_key,
                  family: a.family,
                  value: m.value,
                  ciLow: m.ci_low,
                  ciHigh: m.ci_high,
                  display: `${fmtPct(m.value)} (${m.numerator}/${m.denominator})`,
                };
              })}
              summary={metrics.data.actions.map((a) => `${a.action_key}: ${a.metrics.answer_coverage.numerator} of ${a.metrics.answer_coverage.denominator}`).join("; ")}
              footnote={`n = action executions · ${metrics.data.uncertainty.clusters} clusters`}
            />
          )}

          {metrics.data && (
            <Section title="Computational cost" description="Per action execution, from the run artifacts (sequential batch-1 CPU). Multi-sample actions are charged for every sample.">
              <CostTable actions={metrics.data.actions} />
            </Section>
          )}
        </div>

        <div className="min-w-0 space-y-6">
          <Section title="30-question pilot" description="Progress of the deferred pilot, from its resumable state and the generation cache.">
            <Panel>
              <PilotBlock pilot={pilot} />
            </Panel>
          </Section>

          <Section title="Multi-sample answers" description="Answered executions; the rest abstain.">
            <Panel padded={false}>
              <ul className="divide-y divide-line">
                {multi.map((c) => (
                  <li key={c.action_key} className="flex items-center justify-between gap-3 px-4 py-2.5 text-[12.5px]">
                    <span className="inline-flex items-center gap-2">
                      <span className="size-2 rounded-[2px]" style={{ background: c.action_key.endsWith("SA1") ? "var(--series-semantic)" : "var(--series-multi)" }} aria-hidden />
                      <Mono className="text-fg">{c.action_key}</Mono>
                      <span className="text-fg-3">{c.action_key.endsWith("SA1") ? "semantic agreement · experimental" : "exact match"}</span>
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

          <Section title="Scientific status">
            <Panel padded={false}>
              <ul className="divide-y divide-line text-[12.5px]">
                {statements.statements.map((s) => (
                  <li key={s} className="px-4 py-2.5 leading-relaxed text-fg-2">
                    {s}
                  </li>
                ))}
                {statements.open_items.map((o) => (
                  <li key={o.id} className="flex gap-2 px-4 py-2.5 leading-relaxed text-fg-2">
                    <Badge tone="outline">{o.id}</Badge>
                    <span>{o.text}</span>
                  </li>
                ))}
              </ul>
            </Panel>
          </Section>
        </div>
      </div>

      <Section title="Recorded experiments" description="Finalised runs with their evaluations. Selecting one opens its records.">
        <div className="overflow-hidden rounded-lg border border-line bg-surface">
          {(facts.evaluations ?? []).map((e) => (
            <div key={e.evaluation_id} className="flex flex-col gap-2 border-b border-line px-4 py-3 last:border-0 md:flex-row md:items-center md:justify-between">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[13px] font-medium text-fg">{humanize(e.experiment_id)}</span>
                  {e.evaluation_id === evalId && <Badge tone="accent">Default view</Badge>}
                  {e.regenerated && (
                    <Badge tone="warn" title="Regenerated on 2026-12-12; texts cannot be proven identical to the lost originals">
                      Regenerated
                    </Badge>
                  )}
                </div>
                <p className="mt-1 text-[12px] text-fg-2">
                  <Mono>{e.run_id}</Mono> · <Mono>{e.evaluation_id}</Mono> · {e.questions} questions · {fmtInt(e.records)} evaluation records · {fmtTime(e.evaluated_at)}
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
    </div>
  );
}
