/**
 * One controlled intervention (recorded Phase 2 variant or ad hoc demonstration):
 * original and transformed text, the word-level difference, the validation and
 * governance state, and the features that changed. Shared by the Query Analyzer and
 * the original-versus-transformed Decoding Comparison so that both show the same
 * safeguards (unaudited warning, quarantine withholding, inapplicability).
 */
import { Badge, Meta, Notice, Status } from "@/components/ui/primitives";
import { fmtNum, humanize } from "@/services/format";
import type { Intervention, Operator } from "@/types/api";

export const MEANING_LABEL: Record<Operator["meaning"], string> = {
  control: "Control",
  meaning_preserving: "Meaning-preserving",
  meaning_altering: "Meaning-altering (separate analysis)",
};

function fmtValue(v: unknown): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : fmtNum(v, 3);
  if (typeof v === "boolean") return v ? "yes" : "no";
  return String(v);
}

function Diff({ diff }: { diff: NonNullable<Intervention["diff"]> }) {
  return (
    <p className="rounded-md bg-surface-2 px-3 py-2 text-[13.5px] leading-relaxed">
      {diff.map((d, i) => [
        i > 0 ? " " : null,
        d.op === "equal" ? (
          <span key={i}>{d.text}</span>
        ) : d.op === "insert" ? (
          <ins key={i} className="rounded-[3px] bg-ok-bg px-0.5 text-ok no-underline">
            <span className="sr-only">inserted: </span>
            {d.text}
          </ins>
        ) : (
          <del key={i} className="rounded-[3px] bg-err-bg px-0.5 text-err">
            <span className="sr-only">deleted: </span>
            {d.text}
          </del>
        ),
      ])}
    </p>
  );
}

function CheckItem({ c }: { c: NonNullable<Intervention["automated_checks"]>[number] }) {
  return (
    <li className="text-[12px]">
      <Status tone={c.passed ? "ok" : "err"}>
        {humanize(c.name)}
        {c.detail ? <span className="text-fg-3"> · {c.detail}</span> : null}
      </Status>
    </li>
  );
}

/** Failed checks are always listed; passed ones fold away behind a count. */
function CheckList({ checks }: { checks: NonNullable<Intervention["automated_checks"]> }) {
  const failed = checks.filter((c) => !c.passed);
  const passed = checks.filter((c) => c.passed);
  return (
    <div className="mt-2 space-y-1.5">
      {failed.length > 0 && (
        <ul className="space-y-1" aria-label="Failed automated checks">
          {failed.map((c) => (
            <CheckItem key={c.name} c={c} />
          ))}
        </ul>
      )}
      {passed.length > 0 && (
        <details className="group text-[12px]">
          <summary className="cursor-pointer select-none text-fg-2 hover:text-fg">
            {passed.length} of {checks.length} automated checks passed
          </summary>
          <ul className="mt-1.5 grid gap-x-4 gap-y-1 sm:grid-cols-2" aria-label="Passed automated checks">
            {passed.map((c) => (
              <CheckItem key={c.name} c={c} />
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

export function InterventionResult({ r }: { r: Intervention }) {
  if (!r.applicable) {
    return (
      <Notice tone="neutral" title={`${r.operator.operator_id} does not apply to this question`}>
        <ul className="list-disc pl-4">
          {(r.inapplicability_reasons ?? r.rejection_reasons ?? ["eligibility conditions are not met"]).map((x) => (
            <li key={x}>{x}</li>
          ))}
        </ul>
        <p className="mt-1">No variant is invented when an operator is inapplicable.</p>
      </Notice>
    );
  }
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        <Badge tone={r.mode === "recorded" ? "outline" : "info"}>{r.mode === "recorded" ? "Recorded variant" : "Ad hoc, unaudited"}</Badge>
        <Badge tone={r.operator.meaning === "meaning_altering" ? "warn" : "accent"}>{MEANING_LABEL[r.operator.meaning]}</Badge>
        <Badge tone="outline">
          {r.operator.operator_id} v{r.operator.version}
        </Badge>
        <Badge tone="outline">role: {humanize(r.role)}</Badge>
        {r.quarantined && <Badge tone="err">Quarantined</Badge>}
      </div>
      {!r.withheld && r.human_validation !== "human_validated" && (
        <Notice tone="warn" title={r.mode === "recorded" ? "Not human-validated yet" : "Unaudited variant"}>
          {r.mode === "recorded"
            ? "Only automated checks have been run on this recorded variant. Its human semantic audit (the deferred Phase 2 annotation) is pending, so no result that uses it can be reported as confirmatory until the audit is complete."
            : "Generated on the fly from your question: no human audit, no leakage check, not stored and never usable in an experiment."}
        </Notice>
      )}
      {r.withheld ? (
        <Notice tone="warn" title="Variant withheld">
          This variant is quarantined{r.quarantine_reason ? ` (${r.quarantine_reason})` : ""}; its text is not shown and it is excluded from every analysis.
        </Notice>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          <div>
            <p className="eyebrow mb-1">Original</p>
            <p className="rounded-md border border-line px-3 py-2 text-[13.5px] leading-relaxed text-fg">{r.original_question}</p>
          </div>
          <div>
            <p className="eyebrow mb-1">Transformed</p>
            <p className="rounded-md border border-line px-3 py-2 text-[13.5px] leading-relaxed text-fg">{r.transformed_question}</p>
          </div>
          {r.diff && (
            <div className="md:col-span-2">
              <p className="eyebrow mb-1">Difference</p>
              <Diff diff={r.diff} />
            </div>
          )}
        </div>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <div>
          <p className="mb-1.5 text-[12.5px] font-medium text-fg">Validation</p>
          <Meta
            columns={1}
            items={[
              ["Automated checks", r.automated_check_status ? humanize(r.automated_check_status) : "—"],
              ["Manipulation check", r.manipulation_check ? humanize(r.manipulation_check.status) : "—"],
              ["Leakage check", humanize(r.leakage_finding ?? "not_run")],
              ["Human validation", humanize(r.human_validation)],
              ["Admitted to analysis track", r.usable_in.length ? r.usable_in.map(humanize).join(", ") : "none (not admitted)"],
              ...(r.validation_state ? ([["Validation state", humanize(r.validation_state)]] as [string, string][]) : []),
            ]}
          />
          {r.automated_checks && <CheckList checks={r.automated_checks} />}
        </div>
        <div>
          <p className="mb-1.5 text-[12.5px] font-medium text-fg">Changed features</p>
          {r.changed_features && r.changed_features.length > 0 ? (
            <table className="w-full text-[12px]">
              <caption className="sr-only">Features that changed between the original and the variant</caption>
              <thead className="text-left text-fg-3">
                <tr>
                  <th className="py-1 font-medium">Feature</th>
                  <th className="py-1 text-right font-medium">Before</th>
                  <th className="py-1 text-right font-medium">After</th>
                  <th className="py-1 text-right font-medium">Δ</th>
                </tr>
              </thead>
              <tbody>
                {r.changed_features.map((c) => (
                  <tr key={c.feature_id} className="border-t border-line">
                    <td className="py-1 text-fg">{c.label}</td>
                    <td className="mono py-1 text-right">{fmtValue(c.before)}</td>
                    <td className="mono py-1 text-right">{fmtValue(c.after)}</td>
                    <td className="mono py-1 text-right">{c.delta == null ? "—" : fmtNum(c.delta, 3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="text-[12px] text-fg-2">{r.withheld ? "Withheld with the variant." : "No feature changed."}</p>
          )}
        </div>
      </div>
      {r.notice && <Notice>{r.notice}</Notice>}
    </div>
  );
}

