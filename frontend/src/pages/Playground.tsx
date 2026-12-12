import { Download, Play, RefreshCw, RotateCcw, SlidersHorizontal } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { Drawer } from "@/components/ui/Drawer";
import { Button, Disclosure, ErrorState, Field, KeyValues, LoadingBlock, Meta, Mono, Notice, PageHeader, Panel, Section, Select, Status, inputClass } from "@/components/ui/primitives";
import { LiveAnswerCard, SOURCE_LABEL, liveSource } from "@/features/answers/AnswerViews";
import { JobPanel } from "@/features/jobs/JobPanel";
import { EMPTY_QUESTION, QuestionInput, type QuestionValue } from "@/features/questions/QuestionInput";
import { ApiError } from "@/services/api";
import { STRATEGY_LABEL, actionName, actionParams, downloadBlob, fmtInt, fmtSeconds, fmtTime, shortHash } from "@/services/format";
import { useActions, useHealth, useInferenceStatus, useJob, useSubmitGenerate } from "@/services/queries";
import type { Action, ModelStatus } from "@/types/api";

type Strategy = "greedy" | "temperature" | "top_p" | "min_p";

interface Advanced {
  enabled: boolean;
  strategy: Strategy;
  temperature: string;
  top_p: string;
  min_p: string;
  samples: string;
  seed: string;
  maxNewTokens: string;
  useCache: boolean;
}

const DEFAULT_ADVANCED: Advanced = {
  enabled: false,
  strategy: "temperature",
  temperature: "0.7",
  top_p: "0.9",
  min_p: "0.05",
  samples: "1",
  seed: "",
  maxNewTokens: "128",
  useCache: true,
};

function ModelPanel({ model, enabled }: { model?: ModelStatus; enabled: boolean }) {
  if (!model) return <LoadingBlock rows={4} label="Loading model status" />;
  const state =
    !enabled ? (
      <Status tone="pending">Live inference disabled</Status>
    ) : model.state === "loaded" ? (
      <Status tone="ok">Model ready</Status>
    ) : model.state === "loading" ? (
      <Status tone="info">Loading</Status>
    ) : model.state === "not_installed" ? (
      <Status tone="warn">Not installed</Status>
    ) : model.state === "error" ? (
      <Status tone="err">Load failed</Status>
    ) : (
      <Status tone="info">Installed · loads on first request</Status>
    );
  return (
    <div className="space-y-3">
      <div>
        <p className="text-[13px] font-medium text-fg">Qwen2.5-0.5B-Instruct</p>
        <p className="text-[12px] text-fg-2">Lightweight demonstration model · CPU</p>
      </div>
      {state}
      {model.error && <p className="text-[12px] text-err">{model.error}</p>}
      {(model.unavailable_reason || model.setup) && (
        <Notice tone="warn" title="Live generation unavailable">
          {model.unavailable_reason}
          {model.setup && (
            <p className="mt-1">
              <Mono>{model.setup}</Mono>
            </p>
          )}
        </Notice>
      )}
      <Disclosure summary="Model details" testId="model-details">
        <Meta
          columns={2}
          items={[
            ["Repository", <Mono key="repo" className="break-all">{model.repo_id}</Mono>],
            ["Revision", <Mono key="r">{shortHash(model.revision, 12)}</Mono>],
            ["Parameters", <Mono key="p">{(model.parameters / 1e6).toFixed(0)} M</Mono>],
            ["Device", <Mono key="d">{model.device}</Mono>],
            ["Precision", <Mono key="t">{model.dtype}</Mono>],
            ["Quantization", <Mono key="q">{model.quantization}</Mono>],
            ["Loading time", <Mono key="ls">{fmtSeconds(model.load_s)}</Mono>],
            ["Loaded", <span key="l">{fmtTime(model.loaded_at)}</span>],
          ]}
        />
        <p className="mt-3 text-[11.5px] leading-relaxed text-fg-3">
          The planned 7B research models are not downloaded or run yet; see <Link className="underline underline-offset-2" to="/methodology#roadmap">the roadmap</Link>.
        </p>
      </Disclosure>
    </div>
  );
}

function AdvancedDrawer({ open, onOpenChange, value, onChange, maxTokensLimit }: { open: boolean; onOpenChange: (o: boolean) => void; value: Advanced; onChange: (a: Advanced) => void; maxTokensLimit: number }) {
  const set = (patch: Partial<Advanced>) => onChange({ ...value, ...patch });
  const greedy = value.strategy === "greedy";
  return (
    <Drawer
      open={open}
      onOpenChange={onOpenChange}
      title="Advanced decoding"
      description="A custom configuration is labelled as custom and is not one of the registered research strategies."
      width="w-[min(420px,100vw)]"
      footer={
        <div className="flex justify-between gap-2">
          <Button variant="ghost" icon={<RotateCcw className="size-3.5" />} onClick={() => onChange(DEFAULT_ADVANCED)}>
            Reset
          </Button>
          <Button variant="primary" onClick={() => onOpenChange(false)}>
            Done
          </Button>
        </div>
      }
    >
      <div className="space-y-5">
        <label className="flex items-start gap-2.5 text-[13px]">
          <input type="checkbox" className="mt-0.5 accent-[var(--accent)]" checked={value.enabled} onChange={(e) => set({ enabled: e.target.checked })} />
          <span>
            <span className="font-medium text-fg">Use a custom decoding configuration</span>
            <span className="block text-[12px] text-fg-2">Overrides the selected strategy. Multi-sample custom runs use exact-match majority aggregation.</span>
          </span>
        </label>
        <fieldset disabled={!value.enabled} className="space-y-4 disabled:opacity-50">
          <Field label="Strategy">
            <Select
              label="Strategy"
              value={value.strategy}
              onChange={(v) => set({ strategy: v as Strategy })}
              options={(["greedy", "temperature", "top_p", "min_p"] as Strategy[]).map((s) => ({ value: s, label: STRATEGY_LABEL[s] }))}
            />
          </Field>
          <div className="grid grid-cols-3 gap-3">
            <Field label="Temperature" htmlFor="adv-t" hint={greedy ? "n/a for greedy" : "0 < T ≤ 2"}>
              <input id="adv-t" type="number" step="0.1" min="0.1" max="2" disabled={greedy} value={value.temperature} onChange={(e) => set({ temperature: e.target.value })} className={`${inputClass} mono h-8`} />
            </Field>
            <Field label="Top-p" htmlFor="adv-p" hint={value.strategy === "top_p" ? "0 < p ≤ 1" : "top-p only"}>
              <input id="adv-p" type="number" step="0.05" min="0.05" max="1" disabled={value.strategy !== "top_p"} value={value.top_p} onChange={(e) => set({ top_p: e.target.value })} className={`${inputClass} mono h-8`} />
            </Field>
            <Field label="Min-p" htmlFor="adv-m" hint={value.strategy === "min_p" ? "0 < p < 1" : "min-p only"}>
              <input id="adv-m" type="number" step="0.01" min="0.01" max="0.99" disabled={value.strategy !== "min_p"} value={value.min_p} onChange={(e) => set({ min_p: e.target.value })} className={`${inputClass} mono h-8`} />
            </Field>
          </div>
          <Field label="Samples" htmlFor="adv-s" hint={greedy ? "Greedy is deterministic, so one sample." : "1–5; more than one uses exact-match majority voting."}>
            <input id="adv-s" type="number" min="1" max="5" disabled={greedy} value={greedy ? "1" : value.samples} onChange={(e) => set({ samples: e.target.value })} className={`${inputClass} mono h-8 w-24`} />
          </Field>
        </fieldset>
        <div className="space-y-4 border-t border-line pt-4">
          <Field label="Root seed" htmlFor="adv-seed" hint="Empty uses the Studio's derived seed for this question and action. Ignored by greedy decoding.">
            <input id="adv-seed" type="number" min="0" placeholder="derived" value={value.seed} onChange={(e) => set({ seed: e.target.value })} className={`${inputClass} mono h-8 w-40`} />
          </Field>
          <Field label="Max new tokens" htmlFor="adv-max" hint={`8–${maxTokensLimit} on this CPU deployment.`}>
            <input id="adv-max" type="number" min="8" max={maxTokensLimit} value={value.maxNewTokens} onChange={(e) => set({ maxNewTokens: e.target.value })} className={`${inputClass} mono h-8 w-28`} />
          </Field>
          <label className="flex items-center gap-2.5 text-[13px] text-fg">
            <input type="checkbox" className="accent-[var(--accent)]" checked={value.useCache} onChange={(e) => set({ useCache: e.target.checked })} />
            Reuse identical earlier Studio generations (demo cache). Turn off to always generate fresh.
          </label>
        </div>
      </div>
    </Drawer>
  );
}

function needsConfirmation(error: unknown): number | null {
  if (error instanceof ApiError && error.status === 422) {
    const d = error.detail as { requires_confirmation?: boolean; generations?: number } | undefined;
    if (d?.requires_confirmation) return d.generations ?? null;
  }
  return null;
}

export default function Playground() {
  const health = useHealth();
  const actions = useActions();
  const liveEnabled = health.data?.live.enabled ?? false;
  const inference = useInferenceStatus(liveEnabled);
  const [question, setQuestion] = useState<QuestionValue>(EMPTY_QUESTION);
  const [actionId, setActionId] = useState("A01");
  const [advanced, setAdvanced] = useState<Advanced>(DEFAULT_ADVANCED);
  const [drawer, setDrawer] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [lastBody, setLastBody] = useState<Record<string, unknown> | null>(null);
  const submit = useSubmitGenerate();
  const job = useJob(jobId);

  const maxChars = inference.data?.limits.max_question_chars ?? 500;
  const tokenLimit = inference.data?.limits.max_new_tokens ?? 256;
  const coreActions = actions.data?.actions ?? [];
  const selected: Action | undefined = coreActions.find((a) => a.action_id === actionId);
  const model = inference.data?.model ?? health.data?.live;
  const unavailable = !liveEnabled || model?.state === "not_installed" || model?.state === "disabled";
  const trimmed = question.text.trim();
  const invalid = !trimmed || question.text.length > maxChars;

  const buildBody = (confirm: boolean): Record<string, unknown> => {
    const body: Record<string, unknown> = {
      question: trimmed,
      max_new_tokens: Number(advanced.maxNewTokens) || 128,
      use_cache: advanced.useCache,
      confirm_expensive: confirm,
    };
    if (advanced.seed !== "") body.seed = Number(advanced.seed);
    if (advanced.enabled) {
      const s = advanced.strategy;
      body.action_id = null;
      body.custom = {
        strategy: s,
        temperature: s === "greedy" ? null : Number(advanced.temperature),
        top_p: s === "top_p" ? Number(advanced.top_p) : null,
        min_p: s === "min_p" ? Number(advanced.min_p) : null,
        samples: s === "greedy" ? 1 : Number(advanced.samples) || 1,
      };
    } else {
      body.action_id = actionId;
    }
    return body;
  };

  const run = (confirm = false, body?: Record<string, unknown>) => {
    const payload = body ? { ...body, confirm_expensive: confirm } : buildBody(confirm);
    setLastBody(payload);
    submit.mutate(payload, { onSuccess: (j) => setJobId(j.job_id) });
  };

  const confirmCount = needsConfirmation(submit.error);
  const answer = job.data?.state === "completed" ? job.data.result?.answers[0] : undefined;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Playground"
        description="Ask the lightweight demonstration model a question with one decoding strategy. Outputs here are demonstrations, stored apart from the research artifacts and never added to any experiment."
        meta={
          <>
            <span>
              Recorded research outputs are in <Link className="text-accent-fg underline underline-offset-2" to="/compare">Decoding Comparison</Link> and{" "}
              <Link className="text-accent-fg underline underline-offset-2" to="/runs">Run Explorer</Link>.
            </span>
          </>
        }
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="min-w-0 space-y-6">
          <Panel>
            <QuestionInput value={question} onChange={setQuestion} maxChars={maxChars} />
            <div className="mt-5 border-t border-line pt-4">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <p className="mb-1.5 text-[12.5px] font-medium text-fg">Decoding strategy</p>
                  {actions.isPending ? (
                    <LoadingBlock rows={1} />
                  ) : (
                    <div role="radiogroup" aria-label="Decoding strategy" className="grid grid-cols-2 gap-1.5 sm:grid-cols-5">
                      {coreActions.map((a) => (
                        <button
                          key={a.action_id}
                          type="button"
                          role="radio"
                          aria-checked={!advanced.enabled && actionId === a.action_id}
                          disabled={advanced.enabled}
                          onClick={() => setActionId(a.action_id)}
                          className={`rounded-md border px-2 py-1.5 text-left transition-colors disabled:opacity-40 ${
                            !advanced.enabled && actionId === a.action_id ? "border-accent bg-accent-muted" : "border-line hover:border-line-strong hover:bg-surface-2"
                          }`}
                        >
                          <span className="block text-[12.5px] font-semibold leading-tight text-fg">{actionName(a)}</span>
                          <span className="mono block truncate text-[10.5px] text-fg-2">{a.action_id}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                <p className="text-[12px] text-fg-2">
                  {advanced.enabled ? (
                    <>
                      Custom: <Mono>{STRATEGY_LABEL[advanced.strategy]}</Mono> · {advanced.strategy === "greedy" ? 1 : advanced.samples} sample(s)
                    </>
                  ) : selected ? (
                    <>
                      {actionName(selected)} · <Mono>{actionParams(selected)}</Mono> · {selected.samples} generation{selected.samples > 1 ? "s" : ""}
                      {selected.stochastic ? " · stochastic" : " · deterministic"}
                    </>
                  ) : null}
                  {" · "}max <Mono>{advanced.maxNewTokens}</Mono> new tokens
                </p>
                <div className="flex items-center gap-2">
                  <Button icon={<SlidersHorizontal className="size-3.5" />} onClick={() => setDrawer(true)}>
                    Advanced{advanced.enabled ? " · custom" : ""}
                  </Button>
                  <Button
                    variant="primary"
                    icon={<Play className="size-3.5" />}
                    loading={submit.isPending}
                    disabled={invalid || unavailable || job.data?.state === "running" || job.data?.state === "queued"}
                    onClick={() => run(false)}
                  >
                    Generate
                  </Button>
                </div>
              </div>
            </div>
          </Panel>

          {confirmCount !== null ? (
            <Notice tone="warn" title={`This request needs ${confirmCount} CPU generations`}>
              <p>Multi-sample strategies run every sample on the CPU and can take a minute or more. Confirm to start it.</p>
              <div className="mt-2 flex gap-2">
                <Button size="sm" variant="primary" onClick={() => run(true, lastBody ?? undefined)}>
                  Run {confirmCount} generations
                </Button>
                <Button size="sm" variant="ghost" onClick={() => submit.reset()}>
                  Cancel
                </Button>
              </div>
            </Notice>
          ) : (
            submit.isError && <ErrorState error={submit.error} />
          )}

          {job.data && <JobPanel job={job.data} onRetry={() => lastBody && run(Boolean(lastBody.confirm_expensive), lastBody)} />}

          {answer ? (
            <Section
              title="Result"
              description={answer.label}
              actions={
                <div className="flex flex-wrap gap-2">
                  {liveSource(answer) !== "fresh" && (
                    <Button size="sm" variant="primary" icon={<RefreshCw className="size-3.5" />} disabled={unavailable || !lastBody} onClick={() => lastBody && run(Boolean(lastBody.confirm_expensive), { ...lastBody, use_cache: false })}>
                      Generate fresh
                    </Button>
                  )}
                  <Button
                    size="sm"
                    icon={<Download className="size-3.5" />}
                    onClick={() => downloadBlob(`cqdp_live_${job.data?.job_id}.json`, JSON.stringify(job.data?.result, null, 2))}
                  >
                    Export JSON
                  </Button>
                </div>
              }
            >
              <div className="space-y-3">
                {liveSource(answer) !== "fresh" && (
                  <Notice tone="warn" title={SOURCE_LABEL[liveSource(answer)]}>
                    This response was reused from an earlier identical Studio generation. Measured latency is the original generation time; retrieval took {fmtSeconds(answer.request_wall_s)}. Press Generate fresh to run the model again with the same settings and seed.
                  </Notice>
                )}
                <LiveAnswerCard answer={answer} params={answer.action.custom ? undefined : actionParams(answer.action)} />
                <Disclosure summary="Effective configuration" testId="effective-configuration">
                  <Meta
                    columns={2}
                    items={[
                      ["Strategy", <span key="a">{answer.action.custom ? "custom" : `${actionName(answer.action)} (${answer.action.action_id})`}</span>],
                      ["Root seed", <Mono key="s">{answer.root_seed} ({answer.seed_namespace})</Mono>],
                      ["Max new tokens", <Mono key="m">{answer.max_new_tokens}</Mono>],
                      ["Model", <Mono key="mo">{answer.model.repo_id}@{shortHash(answer.model.revision, 7)}</Mono>],
                      ["Runtime", <Mono key="r">{answer.model.device_type} · {answer.model.dtype}</Mono>],
                      ["Request wall time", <Mono key="w">{fmtSeconds(answer.request_wall_s)}</Mono>],
                      ["Generations", <Mono key="g">{fmtInt(answer.generations.length)} ({SOURCE_LABEL[liveSource(answer)].toLowerCase()})</Mono>],
                    ]}
                  />
                  {answer.effective_decoding && <KeyValues single className="mt-3" data={answer.effective_decoding} />}
                </Disclosure>
              </div>
            </Section>
          ) : (
            !job.data && (
              <div className="rounded-lg border border-dashed border-line-strong px-6 py-8 text-center text-[12.5px] text-fg-2">
                The answer, its tokens, latency and termination appear here after a generation. Nothing is generated until you press Generate.
              </div>
            )
          )}
        </div>

        <aside className="min-w-0 space-y-4">
          <Section title="Model">
            <Panel>{health.isError ? <ErrorState compact error={health.error} /> : <ModelPanel model={model} enabled={liveEnabled} />}</Panel>
          </Section>
          <Notice>
            Factual correctness of these answers is not evaluated yet. Use the Playground to inspect behaviour, not to rank strategies.
          </Notice>
        </aside>
      </div>

      <AdvancedDrawer open={drawer} onOpenChange={setDrawer} value={advanced} onChange={setAdvanced} maxTokensLimit={tokenLimit} />
    </div>
  );
}
