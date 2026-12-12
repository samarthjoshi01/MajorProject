import { clsx } from "clsx";
import * as TooltipPrimitive from "@radix-ui/react-tooltip";
import { AlertTriangle, Check, ChevronRight, CircleSlash, Copy, Info, Loader2, XCircle } from "lucide-react";
import { useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { ApiError } from "@/services/api";

export const cx = clsx;

/* ---------------------------------------------------------------- Button */

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md";

export function Button({
  variant = "secondary",
  size = "md",
  loading = false,
  icon,
  className,
  children,
  disabled,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  icon?: ReactNode;
}) {
  return (
    <button
      type="button"
      disabled={disabled || loading}
      className={cx(
        "inline-flex select-none items-center justify-center gap-1.5 whitespace-nowrap rounded-md font-medium transition-colors duration-100 disabled:opacity-50",
        size === "sm" ? "h-7 px-2.5 text-[12.5px]" : "h-8 px-3 text-[13px]",
        variant === "primary" && "bg-accent text-on-accent hover:bg-accent-hover",
        variant === "secondary" && "border border-line-strong bg-surface text-fg hover:bg-surface-2",
        variant === "ghost" && "text-fg-2 hover:bg-surface-2 hover:text-fg",
        variant === "danger" && "border border-line-strong bg-surface text-err hover:bg-err-bg",
        className,
      )}
      {...rest}
    >
      {loading ? <Loader2 className="size-3.5 animate-spin" aria-hidden /> : icon}
      {children}
    </button>
  );
}

/* --------------------------------------------------------------- Tooltip */

export function Tip({ label, children, side = "top" }: { label: ReactNode; children: ReactNode; side?: "top" | "right" | "bottom" | "left" }) {
  return (
    <TooltipPrimitive.Root delayDuration={250}>
      <TooltipPrimitive.Trigger asChild>{children}</TooltipPrimitive.Trigger>
      <TooltipPrimitive.Portal>
        <TooltipPrimitive.Content
          side={side}
          sideOffset={6}
          className="z-50 max-w-[300px] rounded-md bg-fg px-2.5 py-1.5 text-[12px] leading-snug text-bg shadow-pop"
        >
          {label}
        </TooltipPrimitive.Content>
      </TooltipPrimitive.Portal>
    </TooltipPrimitive.Root>
  );
}

export function InfoTip({ label }: { label: ReactNode }) {
  return (
    <Tip label={label}>
      <button type="button" className="inline-flex text-fg-3 hover:text-fg-2" aria-label="More information">
        <Info className="size-3.5" aria-hidden />
      </button>
    </Tip>
  );
}

/* ----------------------------------------------------------------- Badge */

export type Tone = "neutral" | "accent" | "ok" | "warn" | "err" | "info" | "outline";

export function Badge({ tone = "neutral", children, className, title }: { tone?: Tone; children: ReactNode; className?: string; title?: string }) {
  return (
    <span
      title={title}
      className={cx(
        "inline-flex h-5 items-center gap-1 whitespace-nowrap rounded-[4px] px-1.5 text-[11.5px] font-medium leading-none",
        tone === "neutral" && "bg-surface-3 text-fg-2",
        tone === "accent" && "bg-accent-muted text-accent-fg",
        tone === "ok" && "bg-ok-bg text-ok",
        tone === "warn" && "bg-warn-bg text-warn",
        tone === "err" && "bg-err-bg text-err",
        tone === "info" && "bg-info-bg text-info",
        tone === "outline" && "border border-line-strong text-fg-2",
        className,
      )}
    >
      {children}
    </span>
  );
}

/** A status with an icon and a label; never colour alone. */
export function Status({ tone, children }: { tone: "ok" | "warn" | "err" | "pending" | "info"; children: ReactNode }) {
  const Icon = tone === "ok" ? Check : tone === "warn" ? AlertTriangle : tone === "err" ? XCircle : tone === "info" ? Info : CircleSlash;
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 text-[12.5px]",
        tone === "ok" && "text-ok",
        tone === "warn" && "text-warn",
        tone === "err" && "text-err",
        tone === "info" && "text-info",
        tone === "pending" && "text-fg-2",
      )}
    >
      <Icon className="size-3.5 shrink-0" aria-hidden />
      <span>{children}</span>
    </span>
  );
}

/* ------------------------------------------------------- Layout helpers */

export function PageHeader({ title, description, actions, meta }: { title: string; description?: ReactNode; actions?: ReactNode; meta?: ReactNode }) {
  return (
    <header className="flex flex-col gap-3 border-b border-line pb-5 lg:flex-row lg:items-end lg:justify-between">
      <div className="min-w-0">
        <h1 className="text-[20px] font-semibold leading-tight text-fg">{title}</h1>
        {description && <p className="mt-1.5 max-w-[72ch] text-[13.5px] text-fg-2">{description}</p>}
        {meta && <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[12px] text-fg-2">{meta}</div>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function Section({
  title,
  description,
  actions,
  children,
  className,
  id,
}: {
  title?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  id?: string;
}) {
  return (
    <section className={cx("min-w-0", className)} aria-labelledby={id}>
      {(title || actions) && (
        <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
          <div className="min-w-0">
            {title && (
              <h2 id={id} className="text-[14px] font-semibold text-fg">
                {title}
              </h2>
            )}
            {description && <p className="mt-0.5 text-[12.5px] text-fg-2">{description}</p>}
          </div>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function Panel({ children, className, padded = true }: { children: ReactNode; className?: string; padded?: boolean }) {
  return <div className={cx("rounded-lg border border-line bg-surface", padded && "p-4", className)}>{children}</div>;
}

/** Key-value metadata list with monospace values. */
export function Meta({ items, columns = 2, className }: { items: [ReactNode, ReactNode][]; columns?: 1 | 2 | 3 | 4; className?: string }) {
  return (
    <dl
      className={cx(
        "grid gap-x-6 gap-y-2.5 text-[12.5px]",
        columns === 1 && "grid-cols-1",
        columns === 2 && "grid-cols-1 sm:grid-cols-2",
        columns === 3 && "grid-cols-2 lg:grid-cols-3",
        columns === 4 && "grid-cols-2 lg:grid-cols-4",
        className,
      )}
    >
      {items.map(([k, v], i) => (
        <div key={i} className="min-w-0">
          <dt className="text-fg-3">{k}</dt>
          <dd className="mt-0.5 break-words text-fg">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Mono({ children, className, title }: { children: ReactNode; className?: string; title?: string }) {
  return (
    <span className={cx("mono", className)} title={title}>
      {children}
    </span>
  );
}

/* ---------------------------------------------------------- States */

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx("animate-pulse rounded-md bg-surface-3", className)} aria-hidden />;
}

export function LoadingBlock({ label = "Loading", rows = 3 }: { label?: string; rows?: number }) {
  return (
    <div role="status" aria-live="polite" className="space-y-2.5">
      <span className="sr-only">{label}</span>
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} className={cx("h-4", i === rows - 1 ? "w-2/3" : "w-full")} />
      ))}
    </div>
  );
}

export function EmptyState({ icon, title, children, action }: { icon?: ReactNode; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-line-strong px-6 py-10 text-center">
      {icon && <div className="mb-3 text-fg-3">{icon}</div>}
      <p className="text-[13.5px] font-medium text-fg">{title}</p>
      {children && <div className="mt-1 max-w-[52ch] text-[12.5px] text-fg-2">{children}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry, compact = false }: { error: unknown; onRetry?: () => void; compact?: boolean }) {
  const api = error instanceof ApiError ? error : null;
  const message = api?.message ?? (error instanceof Error ? error.message : "Something went wrong.");
  return (
    <div role="alert" className={cx("rounded-lg border border-err/30 bg-err-bg text-[13px]", compact ? "px-3 py-2" : "px-4 py-3")}>
      <div className="flex items-start gap-2.5">
        <XCircle className="mt-0.5 size-4 shrink-0 text-err" aria-hidden />
        <div className="min-w-0 flex-1">
          <p className="font-medium text-fg">{message}</p>
          {api?.hint && (
            <p className="mt-1 text-fg-2">
              <span className="mono">{api.hint}</span>
            </p>
          )}
        </div>
        {onRetry && (
          <Button size="sm" onClick={onRetry}>
            Retry
          </Button>
        )}
      </div>
    </div>
  );
}

export function Notice({ tone = "info", title, children, className }: { tone?: "info" | "warn" | "neutral"; title?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <div
      className={cx(
        "flex gap-2.5 rounded-lg border px-3.5 py-2.5 text-[12.5px] leading-relaxed",
        tone === "info" && "border-line bg-surface-2 text-fg-2",
        tone === "warn" && "border-warn/25 bg-warn-bg text-fg-2",
        tone === "neutral" && "border-line bg-surface text-fg-2",
        className,
      )}
    >
      {tone === "warn" ? <AlertTriangle className="mt-0.5 size-3.5 shrink-0 text-warn" aria-hidden /> : <Info className="mt-0.5 size-3.5 shrink-0 text-fg-3" aria-hidden />}
      <div className="min-w-0">
        {title && <p className="font-medium text-fg">{title}</p>}
        <div>{children}</div>
      </div>
    </div>
  );
}

/** Accessible tab strip (WAI-ARIA tabs pattern with arrow-key navigation); the caller renders the active panel. */
export function Tabs<T extends string>({
  label,
  value,
  onChange,
  tabs,
  idPrefix,
}: {
  label: string;
  value: T;
  onChange: (v: T) => void;
  tabs: { value: T; label: ReactNode }[];
  idPrefix: string;
}) {
  const move = (dir: number) => {
    const i = tabs.findIndex((t) => t.value === value);
    const next = tabs[(i + dir + tabs.length) % tabs.length];
    onChange(next.value);
    document.getElementById(`${idPrefix}-tab-${next.value}`)?.focus();
  };
  return (
    <div role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map((t) => {
        const on = t.value === value;
        return (
          <button
            key={t.value}
            id={`${idPrefix}-tab-${t.value}`}
            type="button"
            role="tab"
            aria-selected={on}
            aria-controls={`${idPrefix}-panel-${t.value}`}
            tabIndex={on ? 0 : -1}
            onClick={() => onChange(t.value)}
            onKeyDown={(e) => {
              if (e.key === "ArrowRight") move(1);
              if (e.key === "ArrowLeft") move(-1);
            }}
            className={cx(
              "-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-[13px] font-medium transition-colors",
              on ? "border-accent text-fg" : "border-transparent text-fg-2 hover:text-fg",
            )}
          >
            {t.label}
          </button>
        );
      })}
    </div>
  );
}

export function TabPanel({ idPrefix, value, children }: { idPrefix: string; value: string; children: ReactNode }) {
  return (
    <div role="tabpanel" id={`${idPrefix}-panel-${value}`} aria-labelledby={`${idPrefix}-tab-${value}`} tabIndex={0} className="space-y-6 focus-visible:outline-none">
      {children}
    </div>
  );
}

/** Collapsed-by-default panel for provenance, identifiers, timestamps and other technical detail. */
export function Disclosure({
  summary,
  children,
  defaultOpen = false,
  className,
  testId,
}: {
  summary: ReactNode;
  children: ReactNode;
  defaultOpen?: boolean;
  className?: string;
  testId?: string;
}) {
  return (
    <details open={defaultOpen} data-testid={testId} className={cx("group rounded-lg border border-line bg-surface", className)}>
      <summary className="flex cursor-pointer list-none items-center gap-1.5 px-3.5 py-2 text-[12.5px] font-medium text-fg-2 hover:text-fg [&::-webkit-details-marker]:hidden">
        <ChevronRight className="size-3.5 shrink-0 transition-transform group-open:rotate-90" aria-hidden />
        {summary}
      </summary>
      <div className="border-t border-line px-3.5 py-3 text-[12.5px] text-fg-2">{children}</div>
    </details>
  );
}

/** "Not evaluated" placeholder for unavailable constructs: never a zero. */
export function NotEvaluated({ reason }: { reason?: string }) {
  return (
    <Tip label={reason ?? "No validated evaluator exists for this construct yet."}>
      <span tabIndex={0} className="inline-flex items-center gap-1 text-[12.5px] text-fg-2 underline decoration-dotted underline-offset-4">
        <CircleSlash className="size-3.5" aria-hidden />
        Not evaluated
      </span>
    </Tip>
  );
}

/* --------------------------------------------------------- Copy */

export function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [done, setDone] = useState(false);
  return (
    <Button
      size="sm"
      variant="ghost"
      icon={done ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setDone(true);
          window.setTimeout(() => setDone(false), 1400);
        } catch {
          setDone(false);
        }
      }}
      aria-label={label}
    >
      {done ? "Copied" : label}
    </Button>
  );
}

/* --------------------------------------------------------- Form */

export function Field({ label, hint, htmlFor, children, aside }: { label: ReactNode; hint?: ReactNode; htmlFor?: string; children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="min-w-0">
      <div className="mb-1.5 flex items-baseline justify-between gap-2">
        <label htmlFor={htmlFor} className="text-[12.5px] font-medium text-fg">
          {label}
        </label>
        {aside && <span className="text-[11.5px] text-fg-3">{aside}</span>}
      </div>
      {children}
      {hint && <p className="mt-1 text-[11.5px] text-fg-3">{hint}</p>}
    </div>
  );
}

export const inputClass =
  "w-full rounded-md border border-line-strong bg-surface px-2.5 text-[13px] text-fg placeholder:text-fg-3 hover:border-fg-3 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20 disabled:opacity-50";

export function Select({
  value,
  onChange,
  options,
  id,
  label,
  className,
  disabled,
}: {
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string; disabled?: boolean }[];
  id?: string;
  label?: string;
  className?: string;
  disabled?: boolean;
}) {
  return (
    <select
      id={id}
      aria-label={label}
      value={value}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value)}
      className={cx(inputClass, "h-8 appearance-none bg-[length:12px] bg-[right_8px_center] bg-no-repeat pr-7", className)}
      style={{
        backgroundImage:
          "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%237d8984' stroke-width='2'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E\")",
      }}
    >
      {options.map((o) => (
        <option key={o.value} value={o.value} disabled={o.disabled}>
          {o.label}
        </option>
      ))}
    </select>
  );
}

/** Segmented control (radio group semantics). */
export function Segmented<T extends string>({
  value,
  onChange,
  options,
  label,
}: {
  value: T;
  onChange: (v: T) => void;
  options: { value: T; label: ReactNode; disabled?: boolean }[];
  label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-md border border-line-strong bg-surface-2 p-0.5">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          disabled={o.disabled}
          onClick={() => onChange(o.value)}
          className={cx(
            "h-7 rounded-[5px] px-2.5 text-[12.5px] font-medium transition-colors",
            value === o.value ? "bg-surface text-fg shadow-[0_1px_2px_rgb(0_0_0/0.08)]" : "text-fg-2 hover:text-fg",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Thin progress bar from actual counts. */
export function Progress({ value, total, label, tone = "accent" }: { value: number; total: number; label: string; tone?: "accent" | "neutral" }) {
  const pct = total > 0 ? Math.min(100, (value / total) * 100) : 0;
  return (
    <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={total} aria-valuenow={value} className="h-1.5 w-full overflow-hidden rounded-full bg-surface-3">
      <div className={cx("h-full rounded-full transition-[width] duration-300", tone === "accent" ? "bg-accent" : "bg-fg-3")} style={{ width: `${pct}%` }} />
    </div>
  );
}

/** Compact monospace key-value grid for configuration objects (no JSON blobs). */
export function KeyValues({ data, className, single = false }: { data: Record<string, unknown>; className?: string; single?: boolean }) {
  return (
    <dl className={cx("grid grid-cols-1 gap-x-4 gap-y-1 rounded-md bg-surface-2 px-3 py-2 text-[11.5px]", !single && "sm:grid-cols-2", className)}>
      {Object.entries(data).map(([k, v]) => (
        <div key={k} className="flex min-w-0 items-baseline justify-between gap-3">
          <dt className="mono truncate text-fg-3">{k}</dt>
          <dd className="mono truncate text-right text-fg">{v === null || v === undefined ? "null" : typeof v === "object" ? JSON.stringify(v) : String(v)}</dd>
        </div>
      ))}
    </dl>
  );
}
