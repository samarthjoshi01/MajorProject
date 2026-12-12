import { Database, GitBranch, Play, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router";
import { Button, Disclosure, EmptyState, ErrorState, Field, LoadingBlock, Notice, PageHeader, Panel, Segmented, Select, Tip, cx, inputClass } from "@/components/ui/primitives";
import { LiveAnswerCard, RecordedOutcomeCard } from "@/features/answers/AnswerViews";
import { JobPanel } from "@/features/jobs/JobPanel";
import { ChangedFeatures, InterventionResult, MEANING_LABEL, operatorTitle } from "@/features/interventions/InterventionResult";
import { EMPTY_QUESTION, QuestionInput, type QuestionValue } from "@/features/questions/QuestionInput";
import { ApiError } from "@/services/api";
import { actionName, actionNameFromKey, actionParams, experimentName, fmtInt, fmtNum, fmtSeconds } from "@/services/format";
import { useActions, useEvaluationQuestions, useEvaluations, useHealth, useIntervene, useJob, useOperators, useOutcomes, useSubmitCompare, useSubmitGenerate } from "@/services/queries";
import type { Action, Job, LiveAnswer } from "@/types/api";

type Mode = "recorded" | "live" | "intervention";

function useActionParams() {
  const actions = useActions();
  return useMemo(() => {
    const map = new Map<string, string>();
    for (const a of actions.data?.actions ?? []) map.set(a.action_id, actionParams(a));
    for (const v of actions.data?.aggregation_variants ?? []) map.set(v.variant_id, `semantic agreement · τ=${v.similarity_threshold}`);
    const byId = new Map((actions.data?.actions ?? []).map((a) => [a.action_id, a]));
    const name = (key: string) => actionNameFromKey(key, byId);
    return { map, name, actions: actions.data?.actions ?? [], variants: actions.data?.aggregation_variants ?? [], isPending: actions.isPending };
  }, [actions.data, actions.isPending]);
}

function ActionPicker({ options, value, onChange, max, label }: { options: { key: string; name: string; hint: string }[]; value: string[]; onChange: (v: string[]) => void; max: number; label: string }) {
  return (
    <fieldset>
      <legend className="mb-1.5 text-[12.5px] font-medium text-fg">
        {label} <span className="font-normal text-fg-3">({value.length}/{max})</span>
      </legend>
      <div className="flex flex-wrap gap-1.5">
        {options.map((o) => {
          const on = value.includes(o.key);
          const disabled = !on && value.length >= max;
          return (
            <button
              key={o.key}
              type="button"
              aria-pressed={on}
              disabled={disabled}
              title={`${o.key} · ${o.hint}`}
              onClick={() => onChange(on ? value.filter((v) => v !== o.key) : [...value, o.key])}
              className={cx(
                "h-7 rounded-md border px-2 text-[12px] transition-colors disabled:opacity-40",
                on ? "border-accent bg-accent-muted font-semibold text-accent-fg" : "border-line text-fg-2 hover:border-line-strong hover:bg-surface-2",
              )}
            >
              {o.name}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

function Columns({ count, children }: { count: number; children: ReactNode }) {
  return (
    <div className={cx("grid items-start gap-4", count >= 2 && "md:grid-cols-2", count === 3 && "xl:grid-cols-3", count >= 4 && "2xl:grid-cols-4")}>{children}</div>
  );
}

/* ------------------------------------------------------------- recorded */

function RecordedMode() {
  const [params, setParams] = useSearchParams();
  const evaluations = useEvaluations();
  const { map, name, actions, variants } = useActionParams();
  const evalId = params.get("evaluation") ?? evaluations.data?.default_evaluation_id ?? undefined;
  const questions = useEvaluationQuestions(evalId);
  const queryId = params.get("q") ?? questions.data?.questions[0]?.item_id;
  const [selected, setSelected] = useState<string[]>(["A01", "A04", "A09"]);
  const [replicate, setReplicate] = useState("0");
  const outcomes = useOutcomes(evalId, queryId, selected, Number(replicate));
  const set = (k: string, v: string) => {
    const next = new URLSearchParams(params);
    next.set(k, v);
    if (k === "evaluation") next.delete("q");
    setParams(next, { replace: true });
  };
  const ordered = useMemo(() => {
    const rows = outcomes.data?.outcomes ?? [];
    return selected.flatMap((k) => rows.filter((o) => o.action_key === k));
  }, [outcomes.data, selected]);

  return (
    <div className="space-y-5">
      <Panel>
        <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)_120px]">
          <Field label="Evaluation" htmlFor="cmp-eval">
            <Select
              id="cmp-eval"
              value={evalId ?? ""}
              onChange={(v) => set("evaluation", v)}
              options={(evaluations.data?.evaluations ?? []).map((e) => ({ value: e.evaluation_id, label: `${experimentName(e.experiment_id)} · ${e.counts.queries} questions` }))}
            />
          </Field>
          <Field label="Question (training partition)" htmlFor="cmp-q">
            <Select
              id="cmp-q"
              value={queryId ?? ""}
              onChange={(v) => set("q", v)}
              options={(questions.data?.questions ?? []).map((q) => ({ value: q.item_id, label: q.question ?? q.item_id }))}
            />
          </Field>
          <Field label="Replicate" htmlFor="cmp-rep" hint="Stochastic strategies were run 3 times">
            <Select id="cmp-rep" value={replicate} onChange={setReplicate} options={["0", "1", "2"].map((r) => ({ value: r, label: `Replicate ${Number(r) + 1}` }))} />
          </Field>
        </div>
        <div className="mt-4 border-t border-line pt-3">
          <ActionPicker
            label="Decoding strategies"
            max={4}
            value={selected}
            onChange={setSelected}
            options={[...actions.map((a) => ({ key: a.action_id, name: actionName(a), hint: actionParams(a) })), ...variants.map((v) => ({ key: v.variant_id, name: name(v.variant_id), hint: `${v.method} (experimental)` }))]}
          />
        </div>
      </Panel>

      {outcomes.data?.question && (
        <div className="rounded-lg border border-line bg-surface px-4 py-3">
          <p className="mb-1 text-[11.5px] text-fg-3">
            <Tip label={`Training item ${queryId}`}>
              <span tabIndex={0}>Benchmark question · training partition</span>
            </Tip>
          </p>
          <p className="text-[14px] leading-relaxed text-fg">{outcomes.data.question}</p>
        </div>
      )}
      {outcomes.isError && <ErrorState error={outcomes.error} onRetry={() => outcomes.refetch()} />}
      {selected.length === 0 && <EmptyState title="No strategy selected">Choose up to four decoding strategies to compare.</EmptyState>}
      {outcomes.isPending && selected.length > 0 && <LoadingBlock rows={4} />}
      {ordered.length > 0 && (
        <>
          <Columns count={ordered.length}>
            {ordered.map((o) => (
              <RecordedOutcomeCard key={o.evaluation_record_id} outcome={o} name={name(o.action_key)} params={map.get(o.action_key)} />
            ))}
          </Columns>
          {outcomes.data?.note && <p className="text-[11.5px] leading-relaxed text-fg-3">{outcomes.data.note}</p>}
        </>
      )}
    </div>
  );
}

/* ------------------------------------------------------------- live */

function confirmationNeeded(error: unknown): number | null {
  if (error instanceof ApiError && error.status === 422) {
    const d = error.detail as { requires_confirmation?: boolean; generations?: number } | undefined;
    if (d?.requires_confirmation) return d.generations ?? null;
  }
  return null;
}

function ConfirmNotice({ count, onConfirm, onCancel }: { count: number; onConfirm: () => void; onCancel: () => void }) {
  return (
    <Notice tone="warn" title={`This comparison needs ${count} CPU generations`}>
      <p>Each sample of each strategy is generated on the CPU, one at a time. Generations already in the Studio cache are reused. Confirm to start.</p>
      <div className="mt-2 flex gap-2">
        <Button size="sm" variant="primary" onClick={onConfirm}>
          Run {count} generations
        </Button>
        <Button size="sm" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </Notice>
  );
}

function LiveResults({ job, map, onRetry }: { job?: Job; map: Map<string, string>; onRetry: () => void }) {
  if (!job) return null;
  const answers: LiveAnswer[] = job.state === "completed" ? job.result?.answers ?? [] : [];
  return (
    <div className="space-y-4">
      <JobPanel job={job} onRetry={onRetry} />
      {answers.length > 0 && (
        <Columns count={answers.length}>
          {answers.map((a) => (
            <LiveAnswerCard key={a.action.action_id} answer={a} params={map.get(a.action.action_id)} />
          ))}
        </Columns>
      )}
    </div>
  );
}

function LiveSettings({ seed, setSeed, maxTokens, setMaxTokens }: { seed: string; setSeed: (s: string) => void; maxTokens: string; setMaxTokens: (s: string) => void }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:w-[300px]">
      <Field label="Root seed" htmlFor="live-seed" hint="empty = derived">
        <input id="live-seed" type="number" min="0" value={seed} placeholder="derived" onChange={(e) => setSeed(e.target.value)} className={`${inputClass} mono h-8`} />
      </Field>
      <Field label="Max new tokens" htmlFor="live-max">
        <input id="live-max" type="number" min="8" max="256" value={maxTokens} onChange={(e) => setMaxTokens(e.target.value)} className={`${inputClass} mono h-8`} />
      </Field>
    </div>
  );
}

function LiveMode({ disabledReason }: { disabledReason: string | null }) {
  const { map, actions } = useActionParams();
  const [question, setQuestion] = useState<QuestionValue>(EMPTY_QUESTION);
  const [selected, setSelected] = useState<string[]>(["A01", "A04"]);
  const [seed, setSeed] = useState("");
  const [maxTokens, setMaxTokens] = useState("128");
  const [jobId, setJobId] = useState<string | null>(null);
  const [body, setBody] = useState<Record<string, unknown> | null>(null);
  const submit = useSubmitCompare();
  const job = useJob(jobId);
  const active = job.data?.state === "queued" || job.data?.state === "running";

  const send = (payload: Record<string, unknown>) => {
    setBody(payload);
    submit.mutate(payload, { onSuccess: (j) => setJobId(j.job_id) });
  };
  const start = () => {
    const payload: Record<string, unknown> = {
      question: question.text.trim(),
      action_ids: selected,
      max_new_tokens: Number(maxTokens) || 128,
      confirm_expensive: false,
    };
    if (seed !== "") payload.seed = Number(seed);
    send(payload);
  };
  const confirm = confirmationNeeded(submit.error);

  return (
    <div className="space-y-5">
      {disabledReason && <Notice tone="warn" title="Live generation unavailable">{disabledReason}</Notice>}
      <Panel>
        <QuestionInput value={question} onChange={setQuestion} />
        <div className="mt-4 flex flex-col gap-4 border-t border-line pt-3 lg:flex-row lg:items-end lg:justify-between">
          <ActionPicker label="Decoding strategies (2–4)" max={4} value={selected} onChange={setSelected} options={actions.map((a: Action) => ({ key: a.action_id, name: actionName(a), hint: `${actionParams(a)} · ${a.samples} generation(s)` }))} />
          <div className="flex flex-wrap items-end gap-3">
            <LiveSettings seed={seed} setSeed={setSeed} maxTokens={maxTokens} setMaxTokens={setMaxTokens} />
            <Button
              variant="primary"
              icon={<Play className="size-3.5" />}
              disabled={!!disabledReason || !question.text.trim() || question.text.length > 500 || selected.length < 2 || active}
              loading={submit.isPending}
              onClick={start}
            >
              Run comparison
            </Button>
          </div>
        </div>
        <p className="mt-3 text-[11.5px] text-fg-3">
          Single-sample strategies need one generation each; consistency strategies need one per sample. Requests above three generations ask for confirmation first.
        </p>
      </Panel>
      {confirm !== null ? (
        <ConfirmNotice count={confirm} onConfirm={() => body && send({ ...body, confirm_expensive: true })} onCancel={() => submit.reset()} />
      ) : (
        submit.isError && <ErrorState error={submit.error} />
      )}
      {!job.data && !submit.isPending && (
        <EmptyState icon={<Sparkles className="size-6" />} title="Nothing generated yet">
          Defaults to two strategies. Every run is started explicitly, and each response is labelled as freshly generated or cached.
        </EmptyState>
      )}
      <LiveResults job={job.data} map={map} onRetry={() => body && send(body)} />
    </div>
  );
}

/* ------------------------------------------------------------- intervention */

function CostDifference({ a, b, name }: { a?: LiveAnswer; b?: LiveAnswer; name: string }) {
  if (!a || !b) return null;
  const rows: [string, (x: LiveAnswer) => number | null | undefined, (v: number | null | undefined) => string][] = [
    ["Input tokens", (x) => x.cost?.input_tokens, fmtInt],
    ["Output tokens", (x) => x.cost?.output_tokens, fmtInt],
    ["Measured latency", (x) => x.cost?.total_s, fmtSeconds],
    ["Throughput (tokens/s)", (x) => (x.cost && x.cost.generation_s > 0 ? x.cost.output_tokens / x.cost.generation_s : null), (v) => fmtNum(v, 1)],
  ];
  return (
    <Panel padded={false}>
      <div className="border-b border-line px-4 py-2.5">
        <h3 className="text-[13px] font-semibold text-fg">Computational differences</h3>
        <p className="text-[11.5px] text-fg-2">{name}, one generation each. Single measurements on a shared CPU; not an estimate of an effect.</p>
      </div>
      <div tabIndex={0} role="region" aria-label="Computational differences (scrolls horizontally)" className="scroll-thin overflow-x-auto">
        <table className="w-full min-w-[420px] text-[12.5px]">
          <caption className="sr-only">Tokens and latency for the original and the transformed question</caption>
          <thead className="text-left text-fg-3">
            <tr className="border-b border-line">
              <th className="px-4 py-2 font-medium">Measure</th>
              <th className="px-3 py-2 text-right font-medium">Original</th>
              <th className="px-3 py-2 text-right font-medium">Transformed</th>
              <th className="px-4 py-2 text-right font-medium">Difference</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([label, get, fmt]) => {
              const va = get(a);
              const vb = get(b);
              const d = va != null && vb != null ? vb - va : null;
              return (
                <tr key={label} className="border-b border-line last:border-0">
                  <td className="px-4 py-2 text-fg">{label}</td>
                  <td className="mono px-3 py-2 text-right">{fmt(va)}</td>
                  <td className="mono px-3 py-2 text-right">{fmt(vb)}</td>
                  <td className="mono px-4 py-2 text-right">{d == null ? "—" : `${d > 0 ? "+" : d < 0 ? "−" : "±"}${fmt(Math.abs(d))}`}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {(a.cache_status !== "all_new" || b.cache_status !== "all_new") && (
        <p className="border-t border-line px-4 py-2 text-[11.5px] text-fg-3">At least one response was reused from the demo cache; its latency is the originally measured one.</p>
      )}
    </Panel>
  );
}

function InterventionMode({ disabledReason }: { disabledReason: string | null }) {
  const { map, actions } = useActionParams();
  const operators = useOperators();
  const intervene = useIntervene();
  const submitA = useSubmitGenerate();
  const submitB = useSubmitGenerate();
  const [question, setQuestion] = useState<QuestionValue>(EMPTY_QUESTION);
  const [op, setOp] = useState("MP01");
  const [action, setAction] = useState("A01");
  const [jobs, setJobs] = useState<[string | null, string | null]>([null, null]);
  const jobA = useJob(jobs[0]);
  const jobB = useJob(jobs[1]);
  const variant = intervene.data;
  useEffect(() => {
    intervene.reset();
    setJobs([null, null]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [question.text, op]);

  const single = actions.filter((a) => a.samples === 1);
  const selectedAction = single.find((a) => a.action_id === action);
  const strategyName = selectedAction ? actionName(selectedAction) : action;
  const prepare = () =>
    intervene.mutate(question.itemId ? { operator_id: op, item_id: question.itemId } : { operator_id: op, question: question.text.trim() });
  const run = () => {
    if (!variant?.transformed_question) return;
    const base = { action_id: action, max_new_tokens: 128 };
    submitA.mutate({ ...base, question: variant.original_question }, { onSuccess: (j) => setJobs((p) => [j.job_id, p[1]]) });
    submitB.mutate({ ...base, question: variant.transformed_question }, { onSuccess: (j) => setJobs((p) => [p[0], j.job_id]) });
  };
  const ops = (operators.data?.operators ?? []).filter((o) => o.meaning !== "control");
  const runnable = variant?.applicable && !variant.withheld && !!variant.transformed_question;
  const answerA = jobA.data?.state === "completed" ? jobA.data.result?.answers[0] : undefined;
  const answerB = jobB.data?.state === "completed" ? jobB.data.result?.answers[0] : undefined;

  return (
    <div className="space-y-5">
      {disabledReason && <Notice tone="warn" title="Live generation unavailable">{disabledReason}</Notice>}
      <Panel>
        <QuestionInput value={question} onChange={setQuestion} />
        <div className="mt-4 grid gap-3 border-t border-line pt-3 md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_auto] md:items-end">
          <Field label="Transformation" htmlFor="iv-op">
            <Select
              id="iv-op"
              value={op}
              onChange={setOp}
              options={ops.map((o) => ({ value: o.operator_id, label: `${operatorTitle(o.operator_id, o.name)} · ${MEANING_LABEL[o.meaning].toLowerCase()}` }))}
            />
          </Field>
          <Field label="Decoding strategy (single sample)" htmlFor="iv-act">
            <Select id="iv-act" value={action} onChange={setAction} options={single.map((a) => ({ value: a.action_id, label: actionName(a) }))} />
          </Field>
          <Button icon={<GitBranch className="size-3.5" />} disabled={!question.text.trim()} loading={intervene.isPending} onClick={prepare}>
            Prepare variant
          </Button>
        </div>
      </Panel>
      {intervene.isError && <ErrorState error={intervene.error} />}
      {variant && (
        <Panel>
          <InterventionResult r={variant} compact hideFeatures />
        </Panel>
      )}
      {runnable && (
        <Panel>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="max-w-prose text-[12.5px] leading-relaxed text-fg-2">
              Runs <span className="font-medium text-fg">{strategyName}</span> once on each question with the same root seed. Both outputs are exploratory demonstrations: not stored with the research runs and not evaluated.
            </p>
            <Button variant="primary" icon={<Play className="size-3.5" />} disabled={!!disabledReason} loading={submitA.isPending || submitB.isPending} onClick={run}>
              Run on both questions (2 generations)
            </Button>
          </div>
        </Panel>
      )}
      {(submitA.isError || submitB.isError) && <ErrorState error={submitA.error ?? submitB.error} />}
      {(jobA.data || jobB.data) && (
        <div className="grid items-start gap-4 md:grid-cols-2">
          <div className="min-w-0 space-y-3">
            <p className="eyebrow">Original question · exploratory output</p>
            <LiveResults job={jobA.data} map={map} onRetry={run} />
          </div>
          <div className="min-w-0 space-y-3">
            <p className="eyebrow">Transformed question · exploratory output</p>
            <LiveResults job={jobB.data} map={map} onRetry={run} />
          </div>
        </div>
      )}
      {variant && runnable && (
        <div className="grid items-start gap-4 *:min-w-0 grid-cols-[minmax(0,1fr)] lg:grid-cols-2">
          <Panel>
            <p className="mb-1.5 text-[13px] font-semibold text-fg">Changed features</p>
            <ChangedFeatures r={variant} />
          </Panel>
          <CostDifference a={answerA} b={answerB} name={strategyName} />
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------- page */

const CONTEXT: Record<Mode, { title: string; body: string }> = {
  recorded: { title: "Recorded experiment", body: "Responses come from the finalised pilot run on benchmark training questions. Nothing is generated to show them." },
  live: { title: "Exploratory demonstration", body: "Responses are generated by the lightweight demonstration model (or reused from its demo cache) and never enter an experiment." },
  intervention: { title: "Exploratory demonstration", body: "One transformation and one strategy on two questions. A difference between two single outputs is not evidence of an effect." },
};

function ContextNotice({ mode }: { mode: Mode }) {
  return (
    <div className="space-y-2">
      <Notice tone="warn" title={CONTEXT[mode].title}>
        {CONTEXT[mode].body} No strategy is ranked: correctness is not evaluated.
      </Notice>
      <Disclosure summary="What these comparisons can and cannot show" testId="comparison-context">
        <ul className="list-disc space-y-1 pl-4 leading-relaxed">
          <li>Agreement between samples (exact match or the experimental semantic variant) measures consistency, not truth.</li>
          <li>Factual correctness is pending for every output until a validated evaluator or human annotation exists; it is shown as Not evaluated, never as a score.</li>
          <li>Transformations are rule-based. Meaning preservation is intended and checked automatically; human validation has not happened yet. Custom-question transformations are never stored or analysed.</li>
          <li>Latency is measured on a shared CPU, one request at a time. Cached demonstration responses report the originally measured latency.</li>
        </ul>
      </Disclosure>
    </div>
  );
}

export default function Comparison() {
  const [params, setParams] = useSearchParams();
  const mode = (params.get("mode") as Mode | null) ?? "recorded";
  const health = useHealth();
  const live = health.data?.live;
  const disabledReason = !health.data
    ? null
    : !live?.enabled
      ? "Live inference is disabled on this server (started with --no-live). Recorded comparisons remain available."
      : live.state === "not_installed"
        ? live.unavailable_reason ?? "The demonstration model is not installed."
        : null;
  const setMode = (m: Mode) => {
    const next = new URLSearchParams(params);
    next.set("mode", m);
    setParams(next, { replace: true });
  };
  return (
    <div className="space-y-6">
      <PageHeader
        title="Decoding Comparison"
        description="The same question under different decoding strategies, side by side, or one strategy on an original and a transformed question."
        actions={
          <Segmented
            label="Comparison mode"
            value={mode}
            onChange={setMode}
            options={[
              { value: "recorded", label: <span className="inline-flex items-center gap-1.5"><Database className="size-3.5" aria-hidden />Recorded</span> },
              { value: "live", label: <span className="inline-flex items-center gap-1.5"><Sparkles className="size-3.5" aria-hidden />Live</span> },
              { value: "intervention", label: <span className="inline-flex items-center gap-1.5"><GitBranch className="size-3.5" aria-hidden />Original vs transformed</span> },
            ]}
          />
        }
      />
      <ContextNotice mode={mode} />
      {mode === "recorded" ? <RecordedMode /> : mode === "live" ? <LiveMode disabledReason={disabledReason} /> : <InterventionMode disabledReason={disabledReason} />}
    </div>
  );
}
