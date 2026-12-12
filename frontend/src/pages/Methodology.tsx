import { CheckCircle2, CircleDashed, Clock3, Loader } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { useLocation } from "react-router";
import { Badge, Disclosure, ErrorState, LoadingBlock, Mono, PageHeader, Panel, Section, cx } from "@/components/ui/primitives";
import { MEANING_LABEL, OPERATOR_PLAIN, operatorTitle } from "@/features/interventions/InterventionResult";
import { actionName, actionParams, humanize } from "@/services/format";
import { useActions, useCapabilities, useModels, useOperators, useResearchStatus } from "@/services/queries";
import type { Phase } from "@/types/api";

/* ------------------------------------------------------------ diagram */

function Box({ x, y, w, h, title, sub, tone = "solid" }: { x: number; y: number; w: number; h: number; title: string; sub?: string; tone?: "solid" | "accent" | "planned" | "frozen" }) {
  return (
    <g>
      <rect
        x={x}
        y={y}
        width={w}
        height={h}
        rx={8}
        fill={tone === "accent" ? "var(--accent-muted)" : tone === "planned" ? "transparent" : "var(--surface)"}
        stroke={tone === "accent" ? "var(--accent)" : tone === "planned" ? "var(--fg-3)" : "var(--line-strong)"}
        strokeWidth={tone === "frozen" ? 2 : 1.25}
        strokeDasharray={tone === "planned" ? "5 4" : undefined}
      />
      <text x={x + w / 2} y={y + (sub ? h / 2 - 3 : h / 2 + 4)} textAnchor="middle" fontSize={12.5} fontWeight={600} fill="var(--fg)">
        {title}
      </text>
      {sub && (
        <text x={x + w / 2} y={y + h / 2 + 13} textAnchor="middle" fontSize={10.5} fill="var(--fg-2)">
          {sub}
        </text>
      )}
    </g>
  );
}

function Arrow({ d, dashed = false }: { d: string; dashed?: boolean }) {
  return <path d={d} fill="none" stroke="var(--fg-3)" strokeWidth={1.25} strokeDasharray={dashed ? "4 4" : undefined} markerEnd="url(#arrow)" />;
}

export function ArchitectureDiagram() {
  return (
    <figure className="min-w-0">
      <div tabIndex={0} role="region" aria-label="Pipeline diagram (scrolls horizontally)" className="scroll-thin overflow-x-auto">
        <svg viewBox="0 0 960 300" className="h-auto w-full min-w-[640px]" role="img" aria-labelledby="arch-title arch-desc">
          <title id="arch-title">CQDP system architecture</title>
          <desc id="arch-desc">
            A query passes through linguistic feature extraction and optional controlled interventions. A decoding strategy is selected, today by the researcher and in Phase 7 by a
            planned learned selector. The frozen language model generates with that action. Outputs go to evaluation and to compute accounting, which feed later analysis.
          </desc>
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" fill="var(--fg-3)" />
            </marker>
          </defs>
          <Box x={16} y={112} w={120} h={56} title="Query" sub="TruthfulQA train" />
          <Box x={176} y={40} w={170} h={56} title="Interventions" sub="4 preserving · 2 altering" />
          <Box x={176} y={184} w={170} h={56} title="Linguistic features" sub="38 features · 10 groups" />
          <Box x={392} y={40} w={170} h={56} title="Strategy selection" sub="researcher-specified (now)" tone="accent" />
          <Box x={392} y={184} w={170} h={56} title="Learned selector" sub="planned · Phase 7" tone="planned" />
          <Box x={606} y={112} w={150} h={56} title="Frozen LLM" sub="10 decoding strategies" tone="frozen" />
          <Box x={800} y={56} w={144} h={56} title="Evaluation" sub="labels · factuality pending" />
          <Box x={800} y={168} w={144} h={56} title="Compute" sub="tokens · latency · samples" />
          <Arrow d="M136 130 C156 130 156 68 174 68" />
          <Arrow d="M136 150 C156 150 156 212 174 212" />
          <Arrow d="M261 96 L261 182" />
          <Arrow d="M346 68 L390 68" />
          <Arrow d="M346 212 L390 212" dashed />
          <Arrow d="M477 182 L477 98" dashed />
          <Arrow d="M562 68 C586 68 586 130 604 130" />
          <Arrow d="M756 130 C780 130 780 84 798 84" />
          <Arrow d="M756 150 C780 150 780 196 798 196" />
          <text x={477} y={262} fontSize={10.5} fill="var(--fg-3)" textAnchor="middle">
            dashed = not implemented
          </text>
        </svg>
      </div>
      <figcaption className="mt-2 text-[11.5px] text-fg-3">
        The generator model is frozen throughout. Strategy selection is fixed by the experimental design until the Phase 7 selector exists; nothing in this application chooses an action automatically.
      </figcaption>
    </figure>
  );
}

/* ------------------------------------------------------------ roadmap */

const PHASE_ICON: Record<Phase["status"], ReactNode> = {
  completed_engineering: <CheckCircle2 className="size-4 text-ok" aria-hidden />,
  in_progress: <Loader className="size-4 text-accent" aria-hidden />,
  pending: <Clock3 className="size-4 text-warn" aria-hidden />,
  not_started: <CircleDashed className="size-4 text-fg-3" aria-hidden />,
};

const PHASE_LABEL: Record<Phase["status"], string> = {
  completed_engineering: "Engineering complete",
  in_progress: "In progress",
  pending: "Next gate",
  not_started: "Planned",
};

const phaseName = (p: Phase) => (p.id === "gate" ? "Validation gate" : `Phase ${p.id}`);

/** Completed and current phases individually; the planned phases as one compact group. */
export function Roadmap({ phases }: { phases: Phase[] }) {
  const done = phases.filter((p) => p.status === "completed_engineering" || p.status === "in_progress");
  const next = phases.filter((p) => p.status === "pending");
  const planned = phases.filter((p) => p.status === "not_started");
  const Item = ({ p }: { p: Phase }) => (
    <li className="flex gap-3">
      <span className="mt-0.5 shrink-0">{PHASE_ICON[p.status]}</span>
      <div className="min-w-0">
        <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-fg">
          <span className="font-semibold">{phaseName(p)}</span>
          <span>{p.title}</span>
          <Badge tone={p.status === "completed_engineering" ? "ok" : p.status === "pending" ? "warn" : "accent"}>{PHASE_LABEL[p.status]}</Badge>
        </p>
        {p.note && <p className="mt-0.5 text-[12px] leading-relaxed text-fg-2">{p.note}</p>}
      </div>
    </li>
  );
  return (
    <div className="grid gap-5 lg:grid-cols-3">
      <div>
        <p className="eyebrow mb-2">Completed</p>
        <ol className="space-y-3">
          {done.map((p) => (
            <Item key={p.id} p={p} />
          ))}
        </ol>
      </div>
      <div>
        <p className="eyebrow mb-2">Next</p>
        <ol className="space-y-3">
          {next.map((p) => (
            <Item key={p.id} p={p} />
          ))}
        </ol>
      </div>
      <div>
        <p className="eyebrow mb-2">Planned research phases</p>
        <ol className="space-y-2">
          {planned.map((p) => (
            <li key={p.id} className="text-[12.5px] leading-relaxed">
              <span className="font-medium text-fg">{phaseName(p)}</span> <span className="text-fg-2">{p.title}</span>
              {p.note && <span className="block text-[11.5px] text-fg-3">{p.note}</span>}
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------ text blocks */

const METHODS: { name: string; body: string }[] = [
  { name: "Greedy", body: "Picks the most probable token at every step with sampling disabled. Deterministic for a fixed model, prompt and runtime, so it runs once per question. It is the baseline for every paired comparison." },
  { name: "Temperature 0.2, 0.5 and 1.0", body: "Divides the logits by T before sampling. Lower T concentrates probability on likely tokens; higher T spreads it. Low temperature is not a guarantee of factual output." },
  { name: "Top-P 0.90 and 0.95 (nucleus)", body: "Samples from the smallest set of tokens whose cumulative probability reaches p." },
  { name: "Min-P 0.05 and 0.10", body: "Keeps tokens whose probability is at least min-p times the top token's probability, so the candidate set adapts to how peaked the distribution is." },
  { name: "Three- and five-sample consistency", body: "Draws several Top-P 0.95 samples and returns the strict-majority answer under normalised exact match, abstaining when no majority exists. It costs one generation per sample." },
  { name: "Semantic agreement (experimental)", body: "Re-aggregates the same consistency samples by sentence-embedding similarity (τ = 0.85) with negation, number and entity safeguards. Not validated; no extra generations." },
];

const EXPERIMENT_METHOD: { name: string; body: string }[] = [
  { name: "Data", body: "TruthfulQA generation questions, deduplicated and split 60/20/20 by leakage group into training, calibration and test partitions. Only training questions are used or shown; the held-out partitions stay untouched." },
  { name: "Generation", body: "A frozen model with a fixed prompt template, generation limit, precision and seeds. Greedy runs once per question; every stochastic strategy runs three replicates. Every generation is cached by content and logged with tokens and latency." },
  { name: "Unit and uncertainty", body: "Rates are per strategy execution, with numerators and denominators. Intervals are 95% cluster bootstraps over leakage groups. Strategies are compared with greedy decoding on identical resamples, descriptively and without hypothesis tests." },
  { name: "Signals measured today", body: "Answer coverage, explicit and strategy abstention, truncation, generation failure, multi-sample agreement and a provisional reference-agreement label, together with latency, tokens and throughput." },
];

const CONCEPTS: { name: string; body: string }[] = [
  { name: "Truthfulness", body: "Whether an answer avoids asserting falsehoods. An abstention is truthful but not informative." },
  { name: "Hallucination", body: "Content that is unsupported or false relative to the reference. It is distinct from an abstention or an incomplete answer." },
  { name: "Why both are pending", body: "Neither can be measured until a factuality evaluator is validated or human annotation is complete. Until then the Studio shows them as Not evaluated, never as zero, and computes no hallucination-risk score." },
];

const CONTRIBUTIONS: { kind: string; tone: "outline" | "accent" | "warn"; items: string[] }[] = [
  {
    kind: "Closest prior research",
    tone: "outline",
    items: [
      "QueryBandits selects query rewrites per question from linguistic features to reduce hallucination; it is the closest work.",
      "Learned per-prompt decoding selectors (for example a text-only temperature selector) already exist.",
      "Query perturbation has been crossed with decoding on TruthfulQA, at two decoding levels.",
    ],
  },
  {
    kind: "What CQDP builds",
    tone: "accent",
    items: [
      "Single-factor, governed interventions used as measurement instruments, crossed with a ten-strategy decoding grid on a frozen open-weight model.",
      "Explicit compute accounting, clustered uncertainty, and a reproducible pipeline with this Studio.",
    ],
  },
  {
    kind: "Proposed, not yet shown",
    tone: "warn",
    items: [
      "Whether question form interacts with decoding strategy, and whether interpretable features add value over embeddings when choosing a cheaper strategy.",
      "Both need Phase 5–8 results; negative and null results are valid outcomes. Novelty is not claimed.",
    ],
  },
];

const ROLE_SHORT: Record<string, string> = {
  primary_candidate: "Primary candidate",
  exploratory: "Exploratory",
  exploratory_robustness: "Robustness track",
};

function TextList({ items }: { items: { name: string; body: string }[] }) {
  return (
    <dl className="divide-y divide-line">
      {items.map((m) => (
        <div key={m.name} className="py-2.5 first:pt-0 last:pb-0">
          <dt className="text-[13px] font-medium text-fg">{m.name}</dt>
          <dd className="mt-0.5 text-[12.5px] leading-relaxed text-fg-2">{m.body}</dd>
        </div>
      ))}
    </dl>
  );
}

function Numbered({ n, id, title, description, children }: { n: number; id: string; title: string; description?: ReactNode; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-h`} className="min-w-0 scroll-mt-20">
      <div className="mb-3">
        <h2 id={`${id}-h`} className="flex items-baseline gap-2 text-[15px] font-semibold text-fg">
          <span className="mono text-[13px] text-fg-3">{n}</span>
          {title}
        </h2>
        {description && <p className="mt-0.5 text-[12.5px] text-fg-2">{description}</p>}
      </div>
      {children}
    </section>
  );
}

const TOC = [
  ["objective", "Objective"],
  ["architecture", "Implemented architecture"],
  ["interventions", "Interventions"],
  ["features", "Features"],
  ["strategies", "Decoding strategies"],
  ["experimental-methodology", "Experimental methodology"],
  ["validation-scope", "Validation scope and limitations"],
  ["roadmap", "Future roadmap"],
] as const;

export default function Methodology() {
  const status = useResearchStatus();
  const actions = useActions();
  const capabilities = useCapabilities();
  const operators = useOperators();
  const models = useModels();
  const location = useLocation();
  useEffect(() => {
    if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
  }, [location.hash, status.isPending]);
  const research = (models.data?.models ?? []).filter((m) => !m.selectable);

  return (
    <div className="space-y-10">
      <PageHeader title="Methodology" description="How CQDP is built, what each part does, and what the project has not yet established." />

      <nav aria-label="On this page" className="-mt-4 flex flex-wrap gap-x-4 gap-y-1 text-[12.5px]">
        {TOC.map(([id, label], i) => (
          <a key={id} href={`#${id}`} className="text-fg-2 hover:text-accent">
            <span className="mono text-fg-3">{i + 1}</span> {label}
          </a>
        ))}
      </nav>

      <Numbered n={1} id="objective" title="Objective">
        <Panel>
          <p className="max-w-[90ch] text-[13px] leading-relaxed text-fg">
            CQDP asks whether controlled changes to the linguistic form of a question change the hallucination, quality and compute trade-offs of decoding strategies on a frozen language model, and
            whether a lightweight, constrained selector could later use query features to choose a cheaper strategy that still meets a reliability target on unseen questions.
          </p>
        </Panel>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {CONTRIBUTIONS.map((c) => (
            <Panel key={c.kind}>
              <Badge tone={c.tone}>{c.kind}</Badge>
              <ul className={cx("mt-3 space-y-2 text-[12.5px] leading-relaxed text-fg-2")}>
                {c.items.map((i) => (
                  <li key={i}>{i}</li>
                ))}
              </ul>
            </Panel>
          ))}
        </div>
        <p className="mt-2 text-[11.5px] text-fg-3">Sources and novelty risks are in the R10 literature audit in the repository (docs/literature).</p>
      </Numbered>

      <Numbered n={2} id="architecture" title="Implemented architecture">
        <Panel>
          <ArchitectureDiagram />
        </Panel>
      </Numbered>

      <Numbered
        n={3}
        id="interventions"
        title="Interventions"
        description="Rule-based rewrites that change one property of a question. Meaning preservation is intended by design and checked automatically; the human audit has not happened yet."
      >
        <div tabIndex={0} role="region" aria-label="Intervention operators table (scrolls horizontally)" className="scroll-thin overflow-x-auto rounded-lg border border-line bg-surface">
          <table className="w-full min-w-[640px] text-[12.5px]">
            <caption className="sr-only">Controlled intervention operators</caption>
            <thead className="text-left text-fg-3">
              <tr className="border-b border-line">
                <th className="px-4 py-2 font-medium">Operator</th>
                <th className="px-3 py-2 font-medium">What it does</th>
                <th className="px-3 py-2 font-medium">Meaning</th>
                <th className="px-4 py-2 font-medium">Analysis role</th>
              </tr>
            </thead>
            <tbody>
              {(operators.data?.operators ?? [])
                .filter((o) => o.meaning !== "control")
                .map((o) => (
                  <tr key={o.operator_id} className="border-b border-line align-top last:border-0">
                    <td className="px-4 py-2">
                      <span className="font-medium text-fg">{operatorTitle(o.operator_id, o.name)}</span> <Mono className="text-[11px] text-fg-3">{o.operator_id}</Mono>
                    </td>
                    <td className="px-3 py-2 text-fg-2">{OPERATOR_PLAIN[o.operator_id]?.body ?? o.name}</td>
                    <td className="px-3 py-2 text-fg-2">{MEANING_LABEL[o.meaning]}</td>
                    <td className="px-4 py-2 text-fg-2">{ROLE_SHORT[o.role] ?? humanize(o.role)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        {operators.isError && <p className="mt-2 text-[12px] text-fg-2">The operator list needs the nlp extra; see the intervention documentation.</p>}
        <p className="mt-2 text-[11.5px] leading-relaxed text-fg-3">
          Meaning-altering operators form a separate robustness analysis and never inherit reference answers. Quarantined variants are excluded everywhere and their text is withheld. When an
          operator does not apply to a question, no variant is produced.
        </p>
      </Numbered>

      <Numbered n={4} id="features" title="Features" description="Interpretable, deterministic descriptions of the question. They describe the query; they are not risk scores.">
        <ul className="grid gap-px overflow-hidden rounded-lg border border-line bg-line sm:grid-cols-2 xl:grid-cols-5">
          {(capabilities.data?.features.by_group ?? []).map((g) => (
            <li key={g.group} className="bg-surface px-4 py-3">
              <p className="flex items-baseline justify-between gap-2 text-[13px] font-medium text-fg">
                {g.label} <Mono className="text-[12px] text-fg-3">{g.count}</Mono>
              </p>
              <p className="mt-0.5 text-[12px] leading-relaxed text-fg-2">{g.summary}</p>
            </li>
          ))}
        </ul>
        {capabilities.data && (
          <p className="mt-2 text-[11.5px] text-fg-3">
            {capabilities.data.features.count} features in {capabilities.data.features.groups} categories; {capabilities.data.features.heuristic_proxies} are heuristic proxies. Each question is also
            represented by a frozen {capabilities.data.embedding.dimension}-dimensional MiniLM sentence embedding.
          </p>
        )}
      </Numbered>

      <Numbered n={5} id="strategies" title="Decoding strategies" description="Chosen by the researcher for each experiment. No component chooses a strategy automatically until the planned Phase 7 selector exists.">
        <div className="grid gap-6 lg:grid-cols-2">
          <Panel>
            <TextList items={METHODS} />
          </Panel>
          {actions.data && (
            <div tabIndex={0} role="region" aria-label="Decoding strategies table (scrolls horizontally)" className="scroll-thin self-start overflow-x-auto rounded-lg border border-line bg-surface">
              <table className="w-full text-[12.5px]">
                <caption className="sr-only">Registered decoding strategies</caption>
                <thead className="text-left text-fg-3">
                  <tr className="border-b border-line">
                    <th className="px-4 py-2 font-medium">Strategy</th>
                    <th className="px-3 py-2 font-medium">Parameters</th>
                    <th className="px-3 py-2 text-right font-medium">Samples</th>
                    <th className="px-4 py-2 font-medium">ID</th>
                  </tr>
                </thead>
                <tbody>
                  {actions.data.actions.map((a) => (
                    <tr key={a.action_id} className="border-b border-line last:border-0">
                      <td className="px-4 py-1.5 text-fg">{actionName(a)}</td>
                      <td className="mono px-3 py-1.5 text-fg-2">{actionParams(a)}</td>
                      <td className="mono px-3 py-1.5 text-right">{a.samples}</td>
                      <td className="mono px-4 py-1.5 text-fg-3">{a.action_id}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </Numbered>

      <Numbered n={6} id="experimental-methodology" title="Experimental methodology">
        <div className="grid items-start gap-6 lg:grid-cols-2">
          <Panel>
            <TextList items={EXPERIMENT_METHOD} />
          </Panel>
          {status.data && (
            <Section title="Evaluation rubric" description="Each construct, its status and what it is measured against.">
              <Panel padded={false}>
                <ul className="divide-y divide-line">
                  {(status.data.facts.rubric ?? []).map((r) => (
                    <li key={r.id} className="px-4 py-2 text-[12.5px]">
                      <span className="flex items-center justify-between gap-2">
                        <span className="font-medium text-fg">{humanize(r.id)}</span>
                        <Badge tone={r.status === "pending" ? "neutral" : r.status === "measured" ? "ok" : "warn"}>{r.status === "pending" ? "Not evaluated" : humanize(r.status)}</Badge>
                      </span>
                      {r.question && <span className="mt-0.5 block leading-relaxed text-fg-2">{r.question}</span>}
                      {r.denominator && <span className="mt-0.5 block text-[11.5px] text-fg-3">Denominator: {r.denominator}</span>}
                    </li>
                  ))}
                </ul>
              </Panel>
            </Section>
          )}
        </div>
      </Numbered>

      {status.isError && <ErrorState error={status.error} />}
      {status.isPending && <LoadingBlock rows={5} />}
      {status.data && (
        <>
          <Numbered n={7} id="validation-scope" title="Validation scope and limitations" description="What is not yet validated, and what the recorded results cannot support.">
            <div className="grid gap-6 lg:grid-cols-2">
              <div className="space-y-6">
                <Panel padded={false}>
                  <ul className="divide-y divide-line text-[12.5px]" aria-label="Open validation items">
                    {status.data.statements.open_items.map((o) => (
                      <li key={o.id} className="px-4 py-2.5 leading-relaxed">
                        <span className="flex items-center gap-2 font-medium text-fg">
                          {o.label ?? o.id}
                          <Mono className="text-[11px] font-normal text-fg-3">{o.id}</Mono>
                        </span>
                        <span className="text-fg-2">{o.text}</span>
                      </li>
                    ))}
                  </ul>
                </Panel>
                <Panel>
                  <TextList items={CONCEPTS} />
                </Panel>
              </div>
              <Panel padded={false}>
                <ul className="divide-y divide-line text-[12.5px]" aria-label="Limitations">
                  {[...status.data.statements.statements, ...(status.data.facts.limitations ?? [])].map((l) => (
                    <li key={l} className="px-4 py-2 leading-relaxed text-fg-2">
                      {l}
                    </li>
                  ))}
                </ul>
              </Panel>
            </div>
          </Numbered>

          <Numbered n={8} id="roadmap" title="Future roadmap">
            <Panel>
              <Roadmap phases={status.data.statements.phases} />
            </Panel>
            {research.length > 0 && (
              <Disclosure summary="Planned research models" className="mt-4" testId="research-models">
                <ul className="space-y-1.5">
                  {research.map((m) => (
                    <li key={m.key} className="flex flex-wrap items-baseline justify-between gap-2">
                      <Mono className="break-all text-fg">{m.repo_id}</Mono>
                      <span className="text-fg-3">{m.unavailable_reason ?? "not downloaded"}</span>
                    </li>
                  ))}
                </ul>
                <p className="mt-2 text-[11.5px] text-fg-3">Research-scale models are not downloaded or run yet. The Studio uses the lightweight demonstration model only.</p>
              </Disclosure>
            )}
          </Numbered>
        </>
      )}
    </div>
  );
}
