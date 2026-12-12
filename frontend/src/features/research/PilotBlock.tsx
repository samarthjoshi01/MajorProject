import { Badge, Disclosure, Meta, Mono, Notice, Progress } from "@/components/ui/primitives";
import { fmtInt, fmtTime } from "@/services/format";
import type { Pilot } from "@/types/api";

/** Progress of the paused 30-question pilot. Identifiers and timestamps sit in the technical details. */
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
        {pilot.generations_per_query} generations per question. Paused by the project owner; the Studio never resumes it.
      </p>
      <Disclosure summary="Provenance" className="mt-3" testId="pilot-provenance">
        <Meta
          columns={1}
          items={[
            ["Run", <Mono key="r">{pilot.run_id}</Mono>],
            ["Verified", <span key="v">{fmtTime(pilot.verified_at)}</span>],
            [
              "Verification",
              <span key="c">
                {pilot.carried_forward ? "Verified on a machine with the model files; re-checked here against the plan and the generation cache" : "Counted from the resumable state and the generation cache"}
              </span>,
            ],
          ]}
        />
      </Disclosure>
    </div>
  );
}
