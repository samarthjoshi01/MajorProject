import { BarChart3, Download, Table as TableIcon } from "lucide-react";
import { useId, useState, type ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ErrorBar, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Segmented, cx } from "@/components/ui/primitives";
import { FAMILY_COLOR, FAMILY_LABEL, downloadBlob } from "@/services/format";
import type { Family } from "@/types/api";

export interface ChartRow {
  key: string;
  /** Readable strategy name (e.g. "Top-P 0.95"); the key stays visible as a short axis label. */
  name?: string;
  family: Family;
  value: number | null;
  /** Display text for the value, including the denominator where it is a rate. */
  display: string;
  detail?: string;
  ciLow?: number | null;
  ciHigh?: number | null;
}

export function FamilyLegend({ families }: { families: Family[] }) {
  return (
    <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11.5px] text-fg-2" aria-label="Legend">
      {families.map((f) => (
        <li key={f} className="inline-flex items-center gap-1.5">
          <span className="size-2.5 rounded-[2px]" style={{ background: FAMILY_COLOR[f] }} aria-hidden />
          {FAMILY_LABEL[f]}
        </li>
      ))}
    </ul>
  );
}

function ChartTooltip({ active, payload }: { active?: boolean; payload?: { payload: ChartRow }[] }) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload;
  return (
    <div className="rounded-md border border-line bg-surface px-2.5 py-2 text-[12px] shadow-pop">
      <p className="font-medium text-fg">{row.name ?? row.key}</p>
      <p className="text-fg-2">
        {row.name && <span className="mono">{row.key} · </span>}
        {FAMILY_LABEL[row.family]}
      </p>
      <p className="mt-1 text-fg">{row.display}</p>
      {row.ciLow != null && row.ciHigh != null && (
        <p className="mono text-fg-2">
          95% CI {row.ciLow.toFixed(3)}–{row.ciHigh.toFixed(3)}
        </p>
      )}
      {row.detail && <p className="mt-0.5 text-fg-2">{row.detail}</p>}
    </div>
  );
}

/** Maps the short axis keys to readable strategy names, so charts stay legible on laptops. */
export function ActionKeyLegend({ rows }: { rows: { key: string; name?: string }[] }) {
  const named = rows.filter((r) => r.name && r.name !== r.key);
  if (!named.length) return null;
  return (
    <dl className="grid grid-cols-[repeat(auto-fill,minmax(190px,1fr))] gap-x-4 gap-y-0.5 text-[11.5px]" aria-label="Action key">
      {named.map((r) => (
        <div key={r.key} className="flex min-w-0 gap-1.5">
          <dt className="mono shrink-0 text-fg-3">{r.key}</dt>
          <dd className="truncate text-fg-2" title={r.name}>
            {r.name?.replace(" · semantic agreement (experimental)", " · semantic")}
          </dd>
        </div>
      ))}
    </dl>
  );
}

/**
 * Bars per action, coloured by method family. A table view, CSV export and a
 * text summary are always available, so identity is never conveyed by colour
 * alone. Null values are shown as "not available" and are not plotted as zero.
 */
export function ActionChart({
  title,
  description,
  rows,
  yLabel,
  domain,
  percent = false,
  summary,
  height = 220,
  footnote,
  exportName,
}: {
  title: string;
  description?: ReactNode;
  rows: ChartRow[];
  yLabel: string;
  domain?: [number, number];
  percent?: boolean;
  summary: string;
  height?: number;
  footnote?: ReactNode;
  exportName: string;
}) {
  const [view, setView] = useState<"chart" | "table">("chart");
  const id = useId();
  const families = Array.from(new Set(rows.map((r) => r.family)));
  const plotted = rows.map((r) => ({
    ...r,
    plot: r.value,
    err: r.ciLow != null && r.ciHigh != null && r.value != null ? [r.value - r.ciLow, r.ciHigh - r.value] : undefined,
  }));
  const hasCi = plotted.some((r) => r.err);
  const exportCsv = () => {
    const lines = ["action,name,family,value,ci_low,ci_high,display", ...rows.map((r) => [r.key, `"${r.name ?? r.key}"`, r.family, r.value ?? "", r.ciLow ?? "", r.ciHigh ?? "", `"${r.display}"`].join(","))];
    downloadBlob(`${exportName}.csv`, lines.join("\n"), "text/csv");
  };
  return (
    <figure className="min-w-0 rounded-lg border border-line bg-surface" aria-labelledby={`${id}-t`} aria-describedby={`${id}-s`}>
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <h3 id={`${id}-t`} className="text-[13px] font-semibold text-fg">
            {title}
          </h3>
          {description && <p className="mt-0.5 text-[12px] text-fg-2">{description}</p>}
        </div>
        <div className="flex items-center gap-1">
          <Segmented
            label={`${title} view`}
            value={view}
            onChange={setView}
            options={[
              { value: "chart", label: <BarChart3 className="size-3.5" aria-label="Chart" /> },
              { value: "table", label: <TableIcon className="size-3.5" aria-label="Table" /> },
            ]}
          />
          <button type="button" onClick={exportCsv} className="ml-1 inline-flex size-7 items-center justify-center rounded-md text-fg-3 hover:bg-surface-2 hover:text-fg" aria-label={`Export ${title} as CSV`} title="Export CSV">
            <Download className="size-3.5" />
          </button>
        </div>
      </div>
      <p id={`${id}-s`} className="sr-only">
        {summary}
      </p>
      <div className="px-2 pb-2 pt-3">
        {view === "chart" ? (
          <div style={{ height }} className="w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={plotted} margin={{ top: 6, right: 12, bottom: 4, left: 4 }} barCategoryGap="22%">
                <CartesianGrid vertical={false} strokeDasharray="0" />
                <XAxis dataKey="key" tickLine={false} axisLine={{ stroke: "var(--line-strong)" }} interval={0} height={rows.length > 10 ? 46 : 28} angle={rows.length > 10 ? -35 : 0} textAnchor={rows.length > 10 ? "end" : "middle"} />
                <YAxis
                  width={44}
                  tickLine={false}
                  axisLine={false}
                  domain={domain ?? [0, "auto"]}
                  tickFormatter={(v: number) => (percent ? `${Math.round(v * 100)}%` : String(v))}
                  label={{ value: yLabel, angle: -90, position: "insideLeft", offset: 8, style: { fill: "var(--fg-3)", fontSize: 11 } }}
                />
                <Tooltip cursor={{ fill: "var(--surface-2)" }} content={<ChartTooltip />} isAnimationActive={false} />
                <Bar dataKey="plot" radius={[4, 4, 0, 0]} maxBarSize={34} isAnimationActive={false}>
                  {plotted.map((r) => (
                    <Cell key={r.key} fill={FAMILY_COLOR[r.family]} />
                  ))}
                  {hasCi && <ErrorBar dataKey="err" width={4} strokeWidth={1.2} stroke="var(--fg-2)" direction="y" />}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="scroll-thin max-h-[280px] overflow-auto px-2">
            <table className="w-full text-[12.5px]">
              <caption className="sr-only">{title}</caption>
              <thead className="sticky top-0 bg-surface text-left text-fg-3">
                <tr>
                  <th className="py-1.5 font-medium">Action</th>
                  <th className="py-1.5 font-medium">Method</th>
                  <th className="py-1.5 text-right font-medium">Value</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.key} className="border-t border-line">
                    <td className="py-1.5 text-fg">
                      {r.name ?? <span className="mono">{r.key}</span>}
                      {r.name && <span className="mono ml-1.5 text-fg-3">{r.key}</span>}
                    </td>
                    <td className="py-1.5 text-fg-2">{FAMILY_LABEL[r.family]}</td>
                    <td className="mono py-1.5 text-right text-fg">{r.display}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <figcaption className={cx("flex flex-wrap items-center justify-between gap-2 border-t border-line px-4 py-2")}>
        <FamilyLegend families={families} />
        {footnote && <span className="text-[11.5px] text-fg-3">{footnote}</span>}
        {view === "chart" && (
          <div className="w-full border-t border-line pt-2">
            <ActionKeyLegend rows={rows} />
          </div>
        )}
      </figcaption>
    </figure>
  );
}
