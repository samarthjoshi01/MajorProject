import { CheckCircle2, CircleDashed, Clock3, Loader } from "lucide-react";
import type { ReactNode } from "react";
import { Badge, ErrorState, LoadingBlock, Mono, PageHeader, Panel, Section, cx } from "@/components/ui/primitives";
import { actionParams, humanize } from "@/services/format";
import { useActions, useResearchStatus } from "@/services/queries";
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
            A query passes through linguistic feature extraction and optional controlled interventions. A decoding action is selected, today by the researcher and in Phase 7 by a
            planned learned selector. The frozen language model generates with that action. Outputs go to evaluation and to compute accounting, which feed later analysis.
          </desc>
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" fill="var(--fg-3)" />
            </marker>
          </defs>
          <Box x={16} y={112} w={120} h={56} title="Query" sub="TruthfulQA train" />
          <Box x={176} y={40} w={170} h={56} title="Interventions" sub="MP01–MP04 · MA01–MA02" />
          <Box x={176} y={184} w={170} h={56} title="Linguistic features" sub="38 features · 10 groups" />
          <Box x={392} y={40} w={170} h={56} title="Action selection" sub="researcher-specified (now)" tone="accent" />
          <Box x={392} y={184} w={170} h={56} title="Learned selector" sub="planned · Phase 7" tone="planned" />
          <Box x={606} y={112} w={150} h={56} title="Frozen LLM" sub="A01–A10 decoding" tone="frozen" />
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
        The generator model is frozen throughout. Action selection is fixed by the experimental design until the Phase 7 selector exists; nothing in this application chooses an action automatically.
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
  pending: "Pending",
  not_started: "Not started",
};

function Roadmap({ phases }: { phases: Phase[] }) {
  return (
    <ol className="relative space-y-0">
      {phases.map((p, i) => (
        <li key={p.id} className="relative flex gap-3 pb-4 last:pb-0">
          {i < phases.length - 1 && <span className="absolute left-[7.5px] top-6 h-[calc(100%-20px)] w-px bg-line-strong" aria-hidden />}
          <span className="relative mt-0.5 shrink-0 bg-bg">{PHASE_ICON[p.status]}</span>
          <div className="min-w-0">
            <p className="flex flex-wrap items-center gap-2 text-[13px] text-fg">
              <Mono className="font-semibold">{p.id === "gate" ? "Gate" : `Phase ${p.id}`}</Mono>
              <span className="font-medium">{p.title}</span>
              <Badge tone={p.status === "completed_engineering" ? "ok" : p.status === "in_progress" ? "accent" : p.status === "pending" ? "warn" : "neutral"}>{PHASE_LABEL[p.status]}</Badge>
            </p>
            {p.note && <p className="mt-0.5 text-[12px] leading-relaxed text-fg-2">{p.note}</p>}
          </div>
        </li>
      ))}
    </ol>
  );
}

/* ------------------------------------------------------------ text blocks */

const METHODS: { name: string; body: string }[] = [
  { name: "Greedy (A01)", body: "Picks the most probable token at every step with sampling disabled. Deterministic for a fixed model, prompt and runtime, so it runs once per question. It is the baseline for every paired comparison." },
  { name: "Temperature (A02–A04)", body: "Divides the logits by T before sampling. Lower T concentrates probability on likely tokens; higher T spreads it. Low temperature is not a guarantee of factual output." },
  { name: "Top-p / nucleus (A05–A06)", body: "Samples from the smallest set of tokens whose cumulative probability reaches p, after temperature scaling." },
  { name: "Min-p (A07–A08)", body: "Keeps tokens whose probability is at least min_p times the top token's probability, so the candidate set adapts to how peaked the distribution is." },
  { name: "Self-consistency (A09–A10)", body: "Draws several samples from a stochastic base action and returns the strict-majority answer under normalised exact match, abstaining when no majority exists. It costs one generation per sample." },
  { name: "Semantic agreement (A09-SA1, A10-SA1)", body: "Experimental re-aggregation of the same samples by sentence-embedding similarity (τ = 0.85) with negation, number and entity safeguards. Not validated (open item O25); no extra generations." },
];

const INTERVENTIONS: { name: string; body: string }[] = [
  { name: "Meaning-preserving operators (MP01–MP04)", body: "Single-factor rewrites of the question's form, such as clause nesting, that should not change what is asked. Each variant is checked automatically for eligibility, manipulation and leakage, and needs human validation before it can support primary analysis. Primary candidates and exploratory operators are reported separately." },
  { name: "Meaning-altering operators (MA01–MA02)", body: "Rewrites that deliberately change the question, kept as a separate analysis about answerability. They are never pooled with the meaning-preserving variants." },
  { name: "Governance", body: "Quarantined variants are excluded everywhere and their text is withheld. Unaudited variants are labelled as such. When an operator does not apply to a question, no variant is produced." },
];

const CONCEPTS: { name: string; body: string }[] = [
  { name: "Truthfulness", body: "Whether an answer avoids asserting falsehoods. An abstention is truthful but not informative." },
  { name: "Hallucination", body: "Content that is unsupported or false relative to the reference. It is distinct from an abstention or an incomplete answer." },
  { name: "Why both are pending", body: "Neither can be measured until a factuality judge is validated (O26) or human annotation is complete. Until then the Studio shows them as Not evaluated, never as zero, and it computes no hallucination-risk score." },
];

const CONTRIBUTIONS: { kind: string; tone: "outline" | "accent" | "warn"; items: string[] }[] = [
  {
    kind: "Existing methods reused",
    tone: "outline",
    items: [
      "Standard decoding strategies and self-consistency voting.",
      "Query-level risk signals, per-prompt decoding selection and query rewriting all have prior art (see the R10 literature audit in the repository).",
      "Response-surface models and constrained selectors are established methods.",
    ],
  },
  {
    kind: "Engineering implementation",
    tone: "accent",
    items: ["Versioned dataset, split and leakage controls; governed intervention pipeline; 38-feature extractor; resumable cached inference engine; evaluation pipeline with cluster bootstraps; this Studio."],
  },
  {
    kind: "Proposed contributions (unproven)",
    tone: "warn",
    items: [
      "A controlled, audited analysis of how single-factor changes to question form interact with decoding actions on a frozen model.",
      "Whether interpretable query features add value over text embeddings or query-agnostic selection when choosing a cheaper feasible action.",
      "Both require Phase 5–8 results. Negative and null results are valid outcomes.",
    ],
  },
];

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

export default function Methodology() {
  const status = useResearchStatus();
  const actions = useActions();
  return (
    <div className="space-y-8">
      <PageHeader
        title="Methodology"
        description="How CQDP is built, what each decoding action does, what the interventions are for, and what the project has not yet established."
      />

      <Section title="System architecture">
        <Panel>
          <ArchitectureDiagram />
        </Panel>
      </Section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section title="Decoding actions">
          <Panel>
            <TextList items={METHODS} />
            {actions.data && (
              <div tabIndex={0} role="region" aria-label="Decoding actions table (scrolls horizontally)" className="scroll-thin mt-4 overflow-x-auto border-t border-line pt-3">
                <table className="w-full text-[12px]">
                  <caption className="sr-only">Registered decoding actions</caption>
                  <thead className="text-left text-fg-3">
                    <tr>
                      <th className="py-1 font-medium">Action</th>
                      <th className="py-1 font-medium">Strategy</th>
                      <th className="py-1 font-medium">Parameters</th>
                      <th className="py-1 text-right font-medium">Samples</th>
                    </tr>
                  </thead>
                  <tbody>
                    {actions.data.actions.map((a) => (
                      <tr key={a.action_id} className="border-t border-line">
                        <td className="mono py-1 text-fg">{a.action_id}</td>
                        <td className="py-1 text-fg-2">{humanize(a.strategy)}</td>
                        <td className="mono py-1 text-fg-2">{actionParams(a)}</td>
                        <td className="mono py-1 text-right">{a.samples}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
        </Section>
        <div className="space-y-6">
          <Section title="Controlled interventions">
            <Panel>
              <TextList items={INTERVENTIONS} />
            </Panel>
          </Section>
          <Section title="Truthfulness and hallucination">
            <Panel>
              <TextList items={CONCEPTS} />
            </Panel>
          </Section>
        </div>
      </div>

      {status.isError && <ErrorState error={status.error} />}
      {status.isPending && <LoadingBlock rows={5} />}
      {status.data && (
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <Section title="Roadmap" description={`Project state as of ${status.data.statements.as_of}.`}>
            <Panel>
              <Roadmap phases={status.data.statements.phases} />
            </Panel>
          </Section>
          <div className="space-y-6">
            <Section title="Evaluation rubric" description="Each construct, its status and what it is measured against.">
              <Panel padded={false}>
                <ul className="divide-y divide-line">
                  {(status.data.facts.rubric ?? []).map((r) => (
                    <li key={r.id} className="px-4 py-2 text-[12.5px]">
                      <span className="flex items-center justify-between gap-2">
                        <span className="font-medium text-fg">{humanize(r.id)}</span>
                        <Badge tone={r.status === "pending" ? "neutral" : r.status === "measured" ? "ok" : "warn"}>{humanize(r.status)}</Badge>
                      </span>
                      {r.question && <span className="mt-0.5 block leading-relaxed text-fg-2">{r.question}</span>}
                      {r.denominator && <span className="mt-0.5 block text-[11.5px] text-fg-3">Denominator: {r.denominator}</span>}
                    </li>
                  ))}
                </ul>
              </Panel>
            </Section>
            <Section title="Limitations">
              <Panel padded={false}>
                <ul className="divide-y divide-line text-[12.5px]">
                  {[...status.data.statements.statements, ...(status.data.facts.limitations ?? [])].map((l) => (
                    <li key={l} className="px-4 py-2 leading-relaxed text-fg-2">
                      {l}
                    </li>
                  ))}
                </ul>
              </Panel>
            </Section>
          </div>
        </div>
      )}

      <Section title="Contribution boundary" description="What the project reuses, what it builds, and what it proposes but has not shown.">
        <div className="grid gap-4 md:grid-cols-3">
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
      </Section>
    </div>
  );
}
