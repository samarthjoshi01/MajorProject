import { ArrowRight, ScanText, Wand2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { Badge, Button, Disclosure, Tip, EmptyState, ErrorState, InfoTip, LoadingBlock, Meta, Mono, Notice, PageHeader, Panel, Section, cx } from "@/components/ui/primitives";
import { InterventionResult, MEANING_LABEL, OPERATOR_PLAIN, ROLE_LABEL, operatorTitle } from "@/features/interventions/InterventionResult";
import { EMPTY_QUESTION, QuestionInput, type QuestionValue } from "@/features/questions/QuestionInput";
import { fmtNum, humanize } from "@/services/format";
import { useAnalyze, useIntervene, useOperators } from "@/services/queries";
import type { Analysis, Feature, Token } from "@/types/api";

const CUE_LABEL: Record<string, string> = {
  negation: "Negation",
  entity: "Named entity",
  unanchored_pronoun: "Unanchored pronoun",
  third_person_pronoun: "Third-person pronoun",
  demonstrative: "Demonstrative",
  second_person: "Second person",
  spatial_deictic: "Spatial deixis",
  temporal: "Temporal expression",
  wh_word: "Wh-word",
  conditional: "Conditional",
  restrictive: "Restrictive modifier",
  grounding: "Grounding phrase",
  superlative: "Superlative",
};

export function formatFeatureValue(f: Feature): string {
  if (f.value === null) return "missing";
  if (typeof f.value === "boolean") return f.value ? "yes" : "no";
  if (typeof f.value === "number") return Number.isInteger(f.value) ? String(f.value) : fmtNum(f.value, 3);
  return String(f.value);
}

function TokenView({ tokens, entities }: { tokens: Token[]; entities: Analysis["entities"] }) {
  const cues = useMemo(() => Array.from(new Set(tokens.flatMap((t) => t.cues))).sort(), [tokens]);
  const [active, setActive] = useState<string | null>(null);
  return (
    <div>
      <div className="mb-3 flex flex-wrap gap-1.5" role="group" aria-label="Highlight a linguistic cue">
        <button
          type="button"
          aria-pressed={active === null}
          onClick={() => setActive(null)}
          className={cx("h-6 rounded-md border px-2 text-[11.5px]", active === null ? "border-accent bg-accent-muted text-accent-fg" : "border-line text-fg-2 hover:bg-surface-2")}
        >
          All cues
        </button>
        {cues.map((c) => (
          <button
            key={c}
            type="button"
            aria-pressed={active === c}
            onClick={() => setActive(active === c ? null : c)}
            className={cx("h-6 rounded-md border px-2 text-[11.5px]", active === c ? "border-accent bg-accent-muted text-accent-fg" : "border-line text-fg-2 hover:bg-surface-2")}
          >
            {CUE_LABEL[c] ?? humanize(c)} <Mono className="text-fg-3">{tokens.filter((t) => t.cues.includes(c)).length}</Mono>
          </button>
        ))}
        {cues.length === 0 && <span className="text-[12px] text-fg-3">No lexical cue was detected in this question.</span>}
      </div>
      <p className="rounded-md bg-surface-2 px-3 py-3 text-[15px] leading-[2.1]">
        {tokens.map((t) => {
          const hit = active ? t.cues.includes(active) : t.cues.length > 0;
          const label = t.cues.map((c) => CUE_LABEL[c] ?? c).join(", ");
          return (
            <span key={t.i}>
              <span
                title={`${t.text} · ${t.pos}/${t.tag} · ${t.dep}${t.entity ? ` · ${t.entity}` : ""}${label ? ` · ${label}` : ""}`}
                className={cx("rounded-[3px] px-[1px]", hit && "bg-accent-muted text-fg underline decoration-accent decoration-2 underline-offset-4")}
              >
                {t.text}
              </span>
              {hit && label && <span className="sr-only"> ({label})</span>}
              {t.whitespace}
            </span>
          );
        })}
      </p>
      {entities.length > 0 && (
        <p className="mt-2 text-[12px] text-fg-2">
          Entities:{" "}
          {entities.map((e, i) => (
            <span key={i} className="mr-2">
              {e.text} <Mono className="text-fg-3">{e.label}</Mono>
            </span>
          ))}
        </p>
      )}
      <p className="mt-2 text-[11.5px] text-fg-3">Hover a token for its part of speech and dependency. Cues are rule-based highlights from the same parse that produces the features.</p>
    </div>
  );
}

const SUMMARY: { id: string; label: string; tip: string }[] = [
  { id: "length.token_count", label: "Words", tip: "Word tokens, excluding punctuation." },
  { id: "length.sentence_count", label: "Sentences", tip: "Sentences found by the parser." },
  { id: "syntax.max_dependency_depth", label: "Dependency depth", tip: "Longest chain of grammatical dependencies from a word to the sentence root." },
  { id: "syntax.clause_count", label: "Clauses", tip: "Main and dependent clauses (predicate heads)." },
  { id: "entity.named_entity_count", label: "Named entities", tip: "People, places, organisations, dates and similar names found by the parser." },
  { id: "negation.present", label: "Negation", tip: "Whether an explicit negation cue such as not or never occurs." },
];

/** Compact headline features; all 38 remain listed below. */
export function AnalysisSummary({ analysis }: { analysis: Analysis }) {
  const byId = new Map(analysis.groups.flatMap((g) => g.features).map((f) => [f.feature_id, f]));
  return (
    <Panel padded={false}>
      <dl className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6" aria-label="Question summary">
        {SUMMARY.map((item) => {
          const f = byId.get(item.id);
          return (
            <div key={item.id} className="min-w-0 border-line px-4 py-3 [&:not(:last-child)]:border-r max-xl:[&:nth-child(-n+3)]:border-b max-sm:[&:nth-child(-n+4)]:border-b">
              <dt className="flex items-center gap-1.5 text-[12px] text-fg-2">
                {item.label}
                <InfoTip label={item.tip} />
              </dt>
              <dd className="mono mt-1 text-[18px] font-semibold text-fg">{f ? formatFeatureValue(f) : "—"}</dd>
            </div>
          );
        })}
      </dl>
    </Panel>
  );
}

function FeatureGroup({ group }: { group: Analysis["groups"][number] }) {
  return (
    <Panel padded={false} className="mb-4 min-w-0 break-inside-avoid">
      <div className="border-b border-line px-4 py-2.5">
        <h3 className="text-[13px] font-semibold text-fg">{group.label}</h3>
        <p className="text-[11.5px] text-fg-2">{group.summary}</p>
      </div>
      <table className="w-full text-[12.5px]">
        <caption className="sr-only">{group.label} features</caption>
        <tbody>
          {group.features.map((f) => (
            <tr key={f.feature_id} className="border-b border-line last:border-0">
              <th scope="row" className="px-4 py-1.5 text-left font-normal text-fg">
                <span className="inline-flex items-center gap-1.5">
                  {f.label}
                  <InfoTip
                    label={
                      <span>
                        {f.explanation}
                        <span className="mt-1 block opacity-80">
                          {f.feature_id} · expected {f.expected_range}
                          {f.failure_modes ? ` · ${f.failure_modes}` : ""}
                        </span>
                      </span>
                    }
                  />
                  {f.heuristic_proxy && (
                    <Tip label="Heuristic proxy: a rule-based approximation of the construct, not a direct measurement.">
                      <span tabIndex={0}>
                        <Badge tone="warn">proxy</Badge>
                      </span>
                    </Tip>
                  )}
                </span>
              </th>
              <td className="px-4 py-1.5 text-right align-middle">
                {f.value === null ? (
                  <span className="text-fg-3" title={f.missing_reason ?? undefined}>
                    missing{f.missing_reason ? ` · ${humanize(f.missing_reason)}` : ""}
                  </span>
                ) : (
                  <>
                    <Mono className="text-fg">{formatFeatureValue(f)}</Mono>
                    {f.units && f.units !== "boolean" && f.units !== "none" && <span className="ml-1 text-[11px] text-fg-3">{f.units}</span>}
                  </>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  );
}

function InterventionExplorer({ question }: { question: QuestionValue }) {
  const operators = useOperators();
  const intervene = useIntervene();
  const [op, setOp] = useState<string>("MP01");
  const grouped = useMemo(() => {
    const ops = operators.data?.operators ?? [];
    return (["meaning_preserving", "meaning_altering", "control"] as const).map((m) => ({ meaning: m, ops: ops.filter((o) => o.meaning === m) }));
  }, [operators.data]);
  const run = () => {
    if (!question.text.trim()) return;
    intervene.mutate(question.itemId ? { operator_id: op, item_id: question.itemId } : { operator_id: op, question: question.text.trim() });
  };
  return (
    <Section
      title="Intervention explorer"
      description={
        question.itemId
          ? "Benchmark training question: shows the recorded variant, with its validation status."
          : "Custom question: the operator is applied now. The result is an exploratory transformation, not human validated and never used in an analysis."
      }
    >
      <Panel>
        {operators.isError && <ErrorState error={operators.error} />}
        <div className="grid gap-4 lg:grid-cols-3">
          {grouped.map((g) => (
            <fieldset key={g.meaning} className="min-w-0">
              <legend className="mb-1.5 text-[12px] font-medium text-fg-2">{MEANING_LABEL[g.meaning]}</legend>
              <div className="space-y-1.5">
                {g.ops.map((o) => (
                  <label
                    key={o.operator_id}
                    className={cx("flex cursor-pointer items-start gap-2 rounded-md border px-2.5 py-2 text-[12.5px]", op === o.operator_id ? "border-accent bg-accent-muted/60" : "border-line hover:bg-surface-2")}
                  >
                    <input type="radio" name="operator" className="mt-0.5 accent-[var(--accent)]" checked={op === o.operator_id} onChange={() => setOp(o.operator_id)} />
                    <span className="min-w-0">
                      <span className="flex flex-wrap items-center gap-x-1.5">
                        <span className="font-semibold text-fg">{operatorTitle(o.operator_id, o.name)}</span>
                        <Mono className="text-[11px] text-fg-3">{o.operator_id}</Mono>
                      </span>
                      <span className="block text-fg-2">{OPERATOR_PLAIN[o.operator_id]?.body ?? o.name}</span>
                      <span className="block text-[11px] text-fg-3">{ROLE_LABEL[o.role] ?? humanize(o.role)}</span>
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>
          ))}
        </div>
        {operators.data && (
          <p className="mt-3 text-[11.5px] text-fg-3">
            Meaning preservation is intended by design and checked automatically; the human audit has not happened yet. Meaning-altering operators form a separate robustness track. Quarantined variants excluded: <Mono>{operators.data.quarantined_variants}</Mono>.
          </p>
        )}
        <div className="mt-4 flex justify-end border-t border-line pt-3">
          <Button variant="primary" icon={<Wand2 className="size-3.5" />} disabled={!question.text.trim()} loading={intervene.isPending} onClick={run}>
            Apply {operatorTitle(op)}
          </Button>
        </div>
      </Panel>
      <div className="mt-4">
        {intervene.isError && <ErrorState error={intervene.error} />}
        {intervene.data && <InterventionResult r={intervene.data} />}
      </div>
    </Section>
  );
}

export default function QueryAnalyzer() {
  const [params] = useSearchParams();
  const initial = params.get("q")?.slice(0, 500) ?? "";
  const [question, setQuestion] = useState<QuestionValue>(initial ? { text: initial, itemId: null } : EMPTY_QUESTION);
  const analyze = useAnalyze();
  const started = useRef(false);
  useEffect(() => {
    // A question passed in the link (e.g. from the guided demonstration) is analysed live once.
    if (initial && !started.current) {
      started.current = true;
      analyze.mutate(initial);
    }
  }, [initial, analyze]);
  const result = analyze.data;
  const tooLong = question.text.length > 500;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Query Analyzer"
        description="The linguistic features of a question, the parse they come from, and how controlled interventions change them. Features describe the question; they are not risk scores."
      />

      <Panel>
        <QuestionInput value={question} onChange={setQuestion} />
        <div className="mt-3 flex justify-end">
          <Button variant="primary" icon={<ScanText className="size-3.5" />} disabled={!question.text.trim() || tooLong} loading={analyze.isPending} onClick={() => analyze.mutate(question.text.trim())}>
            Analyze
          </Button>
        </div>
      </Panel>

      {analyze.isError && <ErrorState error={analyze.error} onRetry={() => analyze.mutate(question.text.trim())} />}
      {analyze.isPending && (
        <Panel>
          <LoadingBlock label="Parsing and extracting features" rows={5} />
          <p className="mt-3 text-[11.5px] text-fg-3">The first analysis loads spaCy and the sentence encoder and can take a few seconds.</p>
        </Panel>
      )}

      {!result && !analyze.isPending && (
        <EmptyState icon={<ScanText className="size-6" />} title="No question analysed yet">
          Pick a training question or type one, then press Analyze. Analysis runs locally and never calls the language model.
        </EmptyState>
      )}

      {result && (
        <>
          <AnalysisSummary analysis={result} />
          <Section title="Tokens and cues">
            <Panel>
              <TokenView tokens={result.tokens} entities={result.entities} />
            </Panel>
          </Section>
          <Disclosure summary="Analysis record and embedding" testId="analysis-record">
            <Meta
              columns={2}
              items={[
                ["Features", <Mono key="f">{result.feature_count - result.missing_count}/{result.feature_count} present</Mono>],
                ["Feature set", <Mono key="s">{result.feature_set_id}</Mono>],
                ["Registry", <Mono key="r">{result.registry_version}</Mono>],
                ["Analyzer", <Mono key="a">{result.analyzer_id}</Mono>],
                [
                  "Embedding",
                  result.embedding?.available ? (
                    <span key="e">
                      <Mono>{result.embedding.encoder}</Mono>
                      <span className="block text-[11.5px] text-fg-2">
                        <Mono>{result.embedding.dimension}</Mono>-dim · {result.embedding.normalization ?? (result.embedding.normalized ? "L2-normalised" : "raw")} · ‖v‖ <Mono>{fmtNum(result.embedding.l2_norm, 3)}</Mono>
                        {result.embedding.truncated ? " · truncated" : ""} · rev <Mono>{result.embedding.revision?.slice(0, 7)}</Mono>
                      </span>
                    </span>
                  ) : (
                    <span key="e" className="text-fg-2">
                      unavailable{result.embedding?.reason ? ` · ${result.embedding.reason}` : ""}
                    </span>
                  ),
                ],
              ]}
            />
          </Disclosure>
          <Notice>{result.notice}</Notice>
          <Section title={`All ${result.feature_count} features by category`} description="Hover the information icon for how each feature is computed. Proxy marks rule-based approximations of a construct.">
            <div className="gap-4 md:columns-2 2xl:columns-3">
              {result.groups.map((g) => (
                <FeatureGroup key={g.group} group={g} />
              ))}
            </div>
          </Section>
        </>
      )}

      {question.text.trim() ? (
        <InterventionExplorer key={question.itemId ?? "custom"} question={question} />
      ) : (
        <Section title="Intervention explorer" description="Choose or type a question to explore the operators.">
          <p className="flex items-center gap-1.5 text-[12.5px] text-fg-2">
            Operators are applied only to a question you provide <ArrowRight className="size-3.5" aria-hidden />
          </p>
        </Section>
      )}
    </div>
  );
}
