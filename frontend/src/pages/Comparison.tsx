import { Database, GitBranch, Play, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router";
import { Badge, Button, EmptyState, ErrorState, Field, LoadingBlock, Mono, Notice, PageHeader, Panel, Section, Segmented, Select, cx, inputClass } from "@/components/ui/primitives";
import { LiveAnswerCard, RecordedOutcomeCard } from "@/features/answers/AnswerViews";
import { JobPanel } from "@/features/jobs/JobPanel";
import { EMPTY_QUESTION, QuestionInput, type QuestionValue } from "@/features/questions/QuestionInput";
import { ApiError } from "@/services/api";
import { actionParams, humanize } from "@/services/format";
import { useActions, useEvaluationQuestions, useEvaluations, useHealth, useIntervene, useJob, useOperators, useOutcomes, useSubmitCompare, useSubmitGenerate } from "@/services/queries";
import type { Action, Job, LiveAnswer } from "@/types/api";

type Mode = "recorded" | "live" | "intervention";

function useActionParams() {
  const actions = useActions();
  return useMemo(() => {
    const map = new Map<string, string>();
    for (const a of actions.data?.actions ?? []) map.set(a.action_id, actionParams(a));
    for (const v of actions.data?.aggregation_variants ?? []) map.set(v.variant_id, `${v.method} · τ=${v.similarity_threshold}`);
    return { map, actions: actions.data?.actions ?? [], variants: actions.data?.aggregation_variants ?? [], isPending: actions.isPending };
  }, [actions.data, actions.isPending]);
}

function ActionPicker({ options, value, onChange, max, label }: { options: { key: string; hint: string }[]; value: string[]; onChange: (v: string[]) => void; max: number; label: string }) {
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
              title={o.hint}
              onClick={() => onChange(on ? value.filter((v) => v !== o.key) : [...value, o.key])}
              className={cx(
                "h-7 rounded-md border px-2 text-[12px] transition-colors disabled:opacity-40",
                on ? "border-accent bg-accent-muted font-semibold text-accent-fg" : "border-line text-fg-2 hover:border-line-strong hover:bg-surface-2",
              )}
            >
              <span className="mono">{o.key}</span>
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
  const { map, actions, variants } = useActionParams();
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
              options={(evaluations.data?.evaluations ?? []).map((e) => ({ value: e.evaluation_id, label: `${humanize(e.experiment_id)} · ${e.counts.queries} q` }))}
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
          <Field label="Replicate" htmlFor="cmp-rep" hint="Stochastic actions: 3">
            <Select id="cmp-rep" value={replicate} onChange={setReplicate} options={["0", "1", "2"].map((r) => ({ value: r, label: `r${r}` }))} />
          </Field>
        </div>
        <div className="mt-4 border-t border-line pt-3">
          <ActionPicker
            label="Actions"
            max={4}
            value={selected}
            onChange={setSelected}
            options={[...actions.map((a) => ({ key: a.action_id, hint: actionParams(a) })), ...variants.map((v) => ({ key: v.variant_id, hint: `${v.method} (experimental)` }))]}
          />
        </div>
      </Panel>

      {outcomes.data?.question && (
        <div className="rounded-lg border border-line bg-surface px-4 py-3">
          <p className="mb-1 text-[11.5px] text-fg-3">
            Question · <Mono>{queryId}</Mono>
          </p>
          <p className="text-[14px] leading-relaxed text-fg">{outcomes.data.question}</p>
        </div>
      )}
      {outcomes.isError && <ErrorState error={outcomes.error} onRetry={() => outcomes.refetch()} />}
      {selected.length === 0 && <EmptyState title="No action selected">Choose up to four actions to compare.</EmptyState>}
      {outcomes.isPending && selected.length > 0 && <LoadingBlock rows={4} />}
      {ordered.length > 0 && (
        <>
          <Columns count={ordered.length}>
            {ordered.map((o) => (
              <RecordedOutcomeCard key={o.evaluation_record_id} outcome={o} params={map.get(o.action_key)} />
            ))}
          </Columns>
          <Notice>{outcomes.data?.note}</Notice>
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
      <p>Each sample of each action is generated on the CPU, one at a time. Generations already in the Studio cache are reused. Confirm to start.</p>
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
          <ActionPicker label="Actions (2–4)" max={4} value={selected} onChange={setSelected} options={actions.map((a: Action) => ({ key: a.action_id, hint: `${actionParams(a)} · ${a.samples} generation(s)` }))} />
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
          Single-sample actions need one generation each; A09 and A10 need one per sample. Requests above three generations ask for confirmation first.
        </p>
      </Panel>
      {confirm !== null ? (
        <ConfirmNotice count={confirm} onConfirm={() => body && send({ ...body, confirm_expensive: true })} onCancel={() => submit.reset()} />
      ) : (
        submit.isError && <ErrorState error={submit.error} />
      )}
      {!job.data && !submit.isPending && (
        <EmptyState icon={<Sparkles className="size-6" />} title="Nothing generated yet">
          Defaults to two actions. Every run is started explicitly and labelled as a live demonstration.
        </EmptyState>
      )}
      <LiveResults job={job.data} map={map} onRetry={() => body && send(body)} />
    </div>
  );
}

/* ------------------------------------------------------------- intervention */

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

  return (
    <div className="space-y-5">
      <Notice tone="warn" title="Exploratory">
        Compares one action on an original question and one transformed variant. It is a demonstration of the Phase 2 operators, not an experiment: ad hoc variants are unaudited, and a difference between two single outputs is not evidence of an effect.
      </Notice>
      {disabledReason && <Notice tone="warn" title="Live generation unavailable">{disabledReason}</Notice>}
      <Panel>
        <QuestionInput value={question} onChange={setQuestion} />
        <div className="mt-4 grid gap-3 border-t border-line pt-3 md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_auto] md:items-end">
          <Field label="Operator" htmlFor="iv-op">
            <Select
              id="iv-op"
              value={op}
              onChange={setOp}
              options={ops.map((o) => ({ value: o.operator_id, label: `${o.operator_id} · ${o.name} (${o.meaning === "meaning_preserving" ? "meaning-preserving" : "meaning-altering"})` }))}
            />
          </Field>
          <Field label="Action (single sample)" htmlFor="iv-act">
            <Select id="iv-act" value={action} onChange={setAction} options={single.map((a) => ({ value: a.action_id, label: `${a.action_id} · ${actionParams(a)}` }))} />
          </Field>
          <Button icon={<GitBranch className="size-3.5" />} disabled={!question.text.trim()} loading={intervene.isPending} onClick={prepare}>
            Prepare variant
          </Button>
        </div>
      </Panel>
      {intervene.isError && <ErrorState error={intervene.error} />}
      {variant && !variant.applicable && (
        <Notice tone="neutral" title={`${variant.operator.operator_id} does not apply to this question`}>
          {(variant.inapplicability_reasons ?? []).join("; ") || "Eligibility conditions are not met."} No variant is invented.
        </Notice>
      )}
      {variant?.withheld && <Notice tone="warn" title="Variant quarantined">This variant is excluded from every analysis and is not shown or run.</Notice>}
      {runnable && (
        <Panel>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              <Badge tone={variant.mode === "recorded" ? "outline" : "info"}>{variant.mode === "recorded" ? "Recorded Phase 2 variant" : "Ad hoc, unaudited"}</Badge>
              <Badge tone="outline">human validation: {humanize(variant.human_validation)}</Badge>
              <Badge tone="outline">role: {humanize(variant.role)}</Badge>
            </div>
            <Button variant="primary" icon={<Play className="size-3.5" />} disabled={!!disabledReason} loading={submitA.isPending || submitB.isPending} onClick={run}>
              Run {action} on both (2 generations)
            </Button>
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-2">
            <div>
              <p className="eyebrow mb-1">Original</p>
              <p className="text-[13.5px] leading-relaxed text-fg">{variant.original_question}</p>
            </div>
            <div>
              <p className="eyebrow mb-1">Transformed ({variant.operator.operator_id})</p>
              <p className="text-[13.5px] leading-relaxed text-fg">{variant.transformed_question}</p>
            </div>
          </div>
        </Panel>
      )}
      {(submitA.isError || submitB.isError) && <ErrorState error={submitA.error ?? submitB.error} />}
      {(jobA.data || jobB.data) && (
        <div className="grid items-start gap-4 md:grid-cols-2">
          <div className="min-w-0 space-y-3">
            <p className="eyebrow">Original</p>
            <LiveResults job={jobA.data} map={map} onRetry={run} />
          </div>
          <div className="min-w-0 space-y-3">
            <p className="eyebrow">Transformed</p>
            <LiveResults job={jobB.data} map={map} onRetry={run} />
          </div>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------- page */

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
        ? live.unavailable_reason ?? "The engineering model is not installed."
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
        description="The same question under different decoding actions, side by side. Recorded mode reads the finalised research runs; live modes generate new demonstration outputs on request. No action is marked best: correctness is not evaluated."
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
      {mode === "recorded" ? <RecordedMode /> : mode === "live" ? <LiveMode disabledReason={disabledReason} /> : <InterventionMode disabledReason={disabledReason} />}
      <Section>
        <p className="text-[11.5px] leading-relaxed text-fg-3">
          Agreement between samples (exact match or the experimental semantic variant) measures consistency, not truth. Factual correctness is <Mono>pending</Mono> for every output until a validated judge or human annotation exists.
        </p>
      </Section>
    </div>
  );
}
