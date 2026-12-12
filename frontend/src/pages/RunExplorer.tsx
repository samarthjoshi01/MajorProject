import { ArrowDown, ArrowUp, ChevronsUpDown, Download, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";
import { Drawer } from "@/components/ui/Drawer";
import { Badge, Button, CopyButton, Disclosure, EmptyState, ErrorState, Field, KeyValues, LoadingBlock, Meta, Mono, Notice, PageHeader, Panel, Section, Select, cx, inputClass } from "@/components/ui/primitives";
import { LabelList, statusTone } from "@/features/answers/AnswerViews";
import { url } from "@/services/api";
import { experimentName, fmtInt, fmtNum, fmtSeconds, humanize, shortHash } from "@/services/format";
import { useActionNames, useEvaluations, useRecord, useRecords, useRun, useRuns } from "@/services/queries";
import type { RecordRow } from "@/types/api";

type SortKey = "query_id" | "action_id" | "seed" | "generated_tokens" | "generation_s";

/** The model is the same for every record of a run (shown in the run summary and the sidebar); its column is dropped below 1440 px so the table fits a 1366 px laptop. */
const NARROW_HIDDEN = "hidden min-[1440px]:table-cell";

const COLUMNS: { key: string; label: string; sort?: SortKey; align?: "right" }[] = [
  { key: "generation_id", label: "Generation" },
  { key: "query_id", label: "Question", sort: "query_id" },
  { key: "model", label: "Model" },
  { key: "action_id", label: "Strategy", sort: "action_id" },
  { key: "replicate", label: "Rep." },
  { key: "seed", label: "Seed", sort: "seed", align: "right" },
  { key: "status", label: "Status" },
  { key: "tokens", label: "Tokens", sort: "generated_tokens", align: "right" },
  { key: "latency", label: "Latency", sort: "generation_s", align: "right" },
  { key: "eval", label: "Evaluation" },
];

function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = window.setTimeout(() => setV(value), ms);
    return () => window.clearTimeout(t);
  }, [value, ms]);
  return v;
}

function RecordDrawer({ runId, generationId, onClose }: { runId: string; generationId: string | null; onClose: () => void }) {
  const record = useRecord(runId, generationId ?? undefined);
  const r = record.data;
  return (
    <Drawer
      open={!!generationId}
      onOpenChange={(o) => !o && onClose()}
      title={<Mono>{generationId}</Mono>}
      description="Recorded generation with its effective configuration and provenance"
      width="w-[min(680px,100vw)]"
    >
      {record.isPending && <LoadingBlock rows={6} />}
      {record.isError && <ErrorState error={record.error} />}
      {r && (
        <div className="space-y-5">
          <div className="flex flex-wrap gap-2">
            <Badge tone="outline">Recorded</Badge>
            <Badge tone={statusTone(r.completion_status)}>{humanize(r.completion_status)}</Badge>
            <Badge tone="outline">termination: {humanize(r.termination)}</Badge>
          </div>
          <Section title="Question">
            <p className="text-[13.5px] leading-relaxed text-fg">{r.question ?? "Withheld: not a training-partition question."}</p>
            <p className="mt-1 text-[11.5px] text-fg-3">
              {Object.entries(r.query)
                .filter(([, v]) => v)
                .map(([k, v]) => `${humanize(k)} ${v}`)
                .join(" · ")}
            </p>
          </Section>
          <Section title="Response" actions={<CopyButton text={r.response_text} label="Copy response" />}>
            <p className="whitespace-pre-wrap break-words rounded-md bg-surface-2 px-3 py-2.5 text-[13px] leading-relaxed text-fg">{r.response_text}</p>
            <p className="mt-1 text-[11.5px] text-fg-3">
              <Mono>{r.generated_tokens}</Mono> generated tokens
            </p>
          </Section>
          <Section title="Effective configuration">
            <Meta
              columns={2}
              items={[
                ["Action", <Mono key="a">{r.request.action_id} v{r.request.action_version} (base {r.request.base_action_id})</Mono>],
                ["Seed", <Mono key="s">{r.request.seed}</Mono>],
                ["Replicate / sample", <Mono key="r">r{r.request.replicate_index} · s{r.request.sample_index}</Mono>],
                ["Context limit", <Mono key="c">{fmtInt(r.request.context_limit)}</Mono>],
                ["Batch size", <Mono key="b">{r.request.batch_size}</Mono>],
              ]}
            />
            <p className="mb-1 mt-3 text-[12px] text-fg-3">Generation parameters passed to the backend</p>
            <KeyValues data={r.request.decoding} />
          </Section>
          <Section title="Model and tokenizer">
            <Meta columns={2} items={Object.entries(r.model).map(([k, v]) => [humanize(k), <Mono key={k}>{typeof v === "string" && v.length > 40 ? shortHash(v, 16) : String(v)}</Mono>])} />
          </Section>
          <Section title="Measurement and resources">
            <Meta
              columns={2}
              items={Object.entries(r.measurement).map(([k, v]) => [humanize(k), <Mono key={k}>{typeof v === "number" ? fmtNum(v, Number.isInteger(v) ? 0 : 3) : typeof v === "object" ? JSON.stringify(v) : String(v)}</Mono>])}
            />
          </Section>
          <Section title="Cache and source">
            <Meta
              columns={1}
              items={[
                ["Cache", <span key="c">{humanize(r.cache.status)} · <Mono>{shortHash(r.cache.cache_key, 16)}</Mono></span>],
                ...Object.entries(r.source).map(([k, v]) => [humanize(k), <Mono key={k}>{String(v)}</Mono>] as [string, React.ReactNode]),
              ]}
            />
            <p className="mt-1.5 text-[11.5px] text-fg-3">{r.cache.note}</p>
          </Section>
          <Section title="Evaluation labels">
            {r.evaluations.length === 0 ? (
              <p className="text-[12.5px] text-fg-2">This record is not part of any evaluation.</p>
            ) : (
              <div className="space-y-3">
                {r.evaluations.map((e) => (
                  <div key={`${e.evaluation_id}-${e.action_key}`} className="rounded-md border border-line px-3 py-2.5">
                    <p className="mb-2 text-[12px] text-fg-2">
                      <Mono className="text-fg">{e.evaluation_id}</Mono> · {e.action_key} · {humanize(e.generation_status)}
                      {e.exclusions.length > 0 && <> · excluded: {e.exclusions.join(", ")}</>}
                    </p>
                    <LabelList labels={e.labels} />
                  </div>
                ))}
              </div>
            )}
          </Section>
        </div>
      )}
    </Drawer>
  );
}

function SortHeader({ col, sort, order, onSort }: { col: (typeof COLUMNS)[number]; sort: string; order: "asc" | "desc"; onSort: (k: SortKey) => void }) {
  const active = col.sort && sort === col.sort;
  const Icon = !active ? ChevronsUpDown : order === "asc" ? ArrowUp : ArrowDown;
  return (
    <th scope="col" aria-sort={active ? (order === "asc" ? "ascending" : "descending") : undefined} className={cx("whitespace-nowrap px-3 py-2 font-medium", col.align === "right" && "text-right", col.key === "model" && NARROW_HIDDEN)}>
      {col.sort ? (
        <button type="button" onClick={() => onSort(col.sort!)} className={cx("inline-flex items-center gap-1 hover:text-fg", active && "text-fg")}>
          {col.label}
          <Icon className="size-3" aria-hidden />
        </button>
      ) : (
        col.label
      )}
    </th>
  );
}

function Row({ r, onOpen, name }: { r: RecordRow; onOpen: () => void; name: (k: string) => string }) {
  return (
    <tr className="cursor-pointer border-b border-line last:border-0 hover:bg-surface-2" onClick={onOpen}>
      <td className="px-3 py-1.5">
        <button type="button" onClick={(e) => { e.stopPropagation(); onOpen(); }} className="mono text-accent-fg underline-offset-2 hover:underline" aria-label={`Open ${r.generation_id}`}>
          {shortHash(r.generation_id, 14)}
        </button>
      </td>
      <td className="mono px-3 py-1.5 text-fg-2">{shortHash(r.query_id, 14)}</td>
      <td className={cx("mono max-w-[140px] truncate px-3 py-1.5 text-fg-2", NARROW_HIDDEN)} title={r.model}>
        {r.model.split("/").pop()?.split("@")[0]}
      </td>
      <td className="px-3 py-1.5 text-fg" title={r.action_id}>
        {name(r.action_id)}
      </td>
      <td className="mono px-3 py-1.5">
        r{r.replicate_index}·s{r.sample_index}
      </td>
      <td className="mono px-3 py-1.5 text-right">{r.seed}</td>
      <td className="px-3 py-1.5">
        <Badge tone={statusTone(r.completion_status)}>{humanize(r.completion_status)}</Badge>
      </td>
      <td className="mono px-3 py-1.5 text-right">
        {r.input_tokens}→{r.generated_tokens}
      </td>
      <td className="mono px-3 py-1.5 text-right">{fmtSeconds(r.generation_s)}</td>
      <td className="px-3 py-1.5 text-fg-2">{humanize(r.evaluation_status)}</td>
    </tr>
  );
}

export default function RunExplorer() {
  const [params, setParams] = useSearchParams();
  const runs = useRuns();
  const evaluations = useEvaluations();
  const name = useActionNames();
  const defaultRun = evaluations.data?.evaluations.find((e) => e.evaluation_id === evaluations.data?.default_evaluation_id)?.run_id;
  const runId = params.get("run") ?? defaultRun ?? runs.data?.runs[0]?.run_id;
  const run = useRun(runId);
  const [search, setSearch] = useState("");
  const [action, setAction] = useState("");
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState<SortKey>("query_id");
  const [order, setOrder] = useState<"asc" | "desc">("asc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [open, setOpen] = useState<string | null>(null);
  const q = useDebounced(search);
  useEffect(() => setPage(1), [q, action, status, runId, pageSize]);
  const filters = { search: q || undefined, action: action || undefined, status: status || undefined };
  const records = useRecords(runId, { ...filters, sort, order, page, page_size: pageSize });
  const total = records.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const onSort = (k: SortKey) => {
    if (k === sort) setOrder((o) => (o === "asc" ? "desc" : "asc"));
    else {
      setSort(k);
      setOrder("asc");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Run Explorer"
        description="Every generation record of the finalised research runs, with its configuration, provenance and evaluation labels. Training partition only; synthetic test runs are hidden."
        actions={
          runId && (
            <>
              <a className="inline-flex h-8 items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 text-[13px] font-medium hover:bg-surface-2" href={url(`/api/runs/${runId}/export`, { ...filters, format: "csv" })}>
                <Download className="size-3.5" /> CSV
              </a>
              <a className="inline-flex h-8 items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 text-[13px] font-medium hover:bg-surface-2" href={url(`/api/runs/${runId}/export`, { ...filters, format: "json" })}>
                <Download className="size-3.5" /> JSON
              </a>
            </>
          )
        }
      />

      {runs.isError && <ErrorState error={runs.error} onRetry={() => runs.refetch()} />}
      {runs.data && runs.data.runs.length === 0 && <EmptyState title="No recorded run">Restore the data backup and run the verification.</EmptyState>}

      <Panel>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1.4fr)_150px_150px]">
          <Field label="Run" htmlFor="run-sel">
            <Select
              id="run-sel"
              value={runId ?? ""}
              onChange={(v) => setParams({ run: v }, { replace: true })}
              options={(runs.data?.runs ?? []).map((r) => ({ value: r.run_id, label: experimentName(r.experiment_id) }))}
            />
          </Field>
          <Field label="Search" htmlFor="run-search" hint="Question id, generation id or response text">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 size-3.5 text-fg-3" aria-hidden />
              <input id="run-search" value={search} onChange={(e) => setSearch(e.target.value)} className={`${inputClass} h-8 pl-8`} placeholder="Search records" />
            </div>
          </Field>
          <Field label="Strategy" htmlFor="run-act">
            <Select
              id="run-act"
              value={action}
              onChange={setAction}
              options={[{ value: "", label: "All strategies" }, ...Object.keys(run.data?.generations_by_action ?? {}).map((a) => ({ value: a, label: `${name(a)} (${a})` }))]}
            />
          </Field>
          <Field label="Status" htmlFor="run-status">
            <Select
              id="run-status"
              value={status}
              onChange={setStatus}
              options={[{ value: "", label: "All statuses" }, ...Object.keys(run.data?.completion_statuses ?? {}).map((s) => ({ value: s, label: humanize(s) }))]}
            />
          </Field>
        </div>
        {run.data && (
          <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 border-t border-line pt-3 text-[12px] text-fg-2">
            <span>
              <Mono className="text-fg">{fmtInt(run.data.counts.records)}</Mono> records
            </span>
            <span>
              <Mono className="text-fg">{run.data.unique_questions}</Mono> questions
            </span>
            <span>
              <Mono className="text-fg">{fmtInt(run.data.counts.action_outcomes)}</Mono> strategy executions
            </span>
            <span>
              <Mono className="text-fg">{run.data.counts.failures}</Mono> failures
            </span>
            {run.data.regenerated ? <Badge tone="warn">Regenerated</Badge> : <Badge tone="ok">Verified research run</Badge>}
          </div>
        )}
        {run.data && (
          <Disclosure summary="Run provenance" className="mt-3" testId="run-provenance">
            <Meta
              columns={2}
              items={[
                ["Run", <Mono key="r">{run.data.run_id}</Mono>],
                ["Content hash", <Mono key="h">{shortHash(run.data.content_hash, 24)}</Mono>],
                ["Experiment", <Mono key="e">{run.data.experiment_id}</Mono>],
                ["Kind", <span key="k">{humanize(run.data.experiment_kind)}</span>],
              ]}
            />
          </Disclosure>
        )}
      </Panel>

      {records.isError && <ErrorState error={records.error} onRetry={() => records.refetch()} />}
      <div tabIndex={0} role="region" aria-label="Generation records table (scrolls horizontally)" className={cx("scroll-thin overflow-x-auto rounded-lg border border-line bg-surface transition-opacity", records.isPlaceholderData && "opacity-60")}>
        <table className="w-full min-w-[900px] whitespace-nowrap text-[12.5px] max-[1439px]:[&_td]:px-2.5 max-[1439px]:[&_th]:px-2.5 min-[1440px]:min-w-[980px]">
          <caption className="sr-only">Generation records of {runId}</caption>
          <thead className="text-left text-fg-3">
            <tr className="border-b border-line">
              {COLUMNS.map((c) => (
                <SortHeader key={c.key} col={c} sort={sort} order={order} onSort={onSort} />
              ))}
            </tr>
          </thead>
          <tbody>
            {records.isPending && (
              <tr>
                <td colSpan={COLUMNS.length} className="px-4 py-4">
                  <LoadingBlock rows={6} />
                </td>
              </tr>
            )}
            {records.data?.items.map((r) => <Row key={r.generation_id} r={r} name={name} onOpen={() => setOpen(r.generation_id)} />)}
            {records.data && records.data.items.length === 0 && (
              <tr>
                <td colSpan={COLUMNS.length} className="px-4 py-8 text-center text-fg-2">
                  No record matches these filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 text-[12px] text-fg-2">
        <span>
          <Mono>{fmtInt(total)}</Mono> records · page <Mono>{page}</Mono> of <Mono>{pages}</Mono>
        </span>
        <div className="flex items-center gap-2">
          <Select label="Rows per page" className="w-[96px]" value={String(pageSize)} onChange={(v) => setPageSize(Number(v))} options={["25", "50", "100"].map((v) => ({ value: v, label: `${v} rows` }))} />
          <Button size="sm" disabled={page <= 1} onClick={() => setPage(1)}>
            First
          </Button>
          <Button size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            Previous
          </Button>
          <Button size="sm" disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>
            Next
          </Button>
        </div>
      </div>
      <Notice>Exports contain recorded benchmark responses. They are for local, authorised research use and must not be committed or shared publicly.</Notice>
      {runId && <RecordDrawer runId={runId} generationId={open} onClose={() => setOpen(null)} />}
    </div>
  );
}
