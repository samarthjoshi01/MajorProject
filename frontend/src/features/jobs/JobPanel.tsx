import { Ban, CheckCircle2, Clock, Loader2, RotateCcw, XCircle } from "lucide-react";
import { Button, ErrorState, Mono, Progress, cx } from "@/components/ui/primitives";
import { fmtSeconds } from "@/services/format";
import { useCancelJob } from "@/services/queries";
import type { Job } from "@/types/api";

const STATE_LABEL: Record<Job["state"], string> = {
  queued: "Queued",
  running: "Running",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};

function elapsed(job: Job): number | null {
  if (!job.started_at) return null;
  const end = job.finished_at ? new Date(job.finished_at).getTime() : Date.now();
  return (end - new Date(job.started_at).getTime()) / 1000;
}

/** Real job state from the backend: queue position, generation counts, cancel and retry. */
export function JobPanel({ job, onRetry }: { job: Job; onRetry?: () => void }) {
  const cancel = useCancelJob();
  const active = job.state === "queued" || job.state === "running";
  const { completed_generations: done, total_generations: total } = job.progress;
  const Icon = job.state === "completed" ? CheckCircle2 : job.state === "failed" ? XCircle : job.state === "cancelled" ? Ban : job.state === "queued" ? Clock : Loader2;
  const secs = elapsed(job);
  return (
    <div className="rounded-lg border border-line bg-surface px-4 py-3" aria-live="polite">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <Icon
            className={cx(
              "size-4 shrink-0",
              job.state === "running" && "animate-spin text-accent",
              job.state === "completed" && "text-ok",
              job.state === "failed" && "text-err",
              (job.state === "cancelled" || job.state === "queued") && "text-fg-2",
            )}
            aria-hidden
          />
          <div className="min-w-0">
            <p className="text-[13px] font-medium text-fg">
              {STATE_LABEL[job.state]}
              {job.state === "queued" && job.queue_position != null && <span className="font-normal text-fg-2"> · position {job.queue_position}</span>}
              {active && job.stage && <span className="font-normal text-fg-2"> · {job.stage}</span>}
              {job.deduplicated && <span className="font-normal text-fg-2"> · joined an identical running request</span>}
            </p>
            <p className="text-[11.5px] text-fg-3">
              <span title={`Job ${job.job_id}`}>
                <Mono>{done}/{total}</Mono> {job.progress.unit}
              </span>
              {secs !== null && <> · {fmtSeconds(secs)}</>}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {active && (
            <Button size="sm" variant="danger" loading={cancel.isPending} disabled={job.cancel_requested} onClick={() => cancel.mutate(job.job_id)}>
              {job.cancel_requested ? "Cancelling…" : "Cancel"}
            </Button>
          )}
          {!active && job.state !== "completed" && onRetry && (
            <Button size="sm" icon={<RotateCcw className="size-3.5" />} onClick={onRetry}>
              Retry
            </Button>
          )}
        </div>
      </div>
      {active && (
        <div className="mt-2.5">
          <Progress value={done} total={total} label="Generations completed" />
          <p className="mt-1.5 text-[11.5px] text-fg-3">
            Progress counts finished generations on the CPU; there is no token streaming. You can leave this page while it runs. Cancelling takes effect at the next generation boundary.
          </p>
        </div>
      )}
      {job.error && (
        <div className="mt-2.5">
          <ErrorState compact error={new Error(`${job.error.message}${job.error.hint ? ` — ${job.error.hint}` : ""}`)} />
        </div>
      )}
    </div>
  );
}
