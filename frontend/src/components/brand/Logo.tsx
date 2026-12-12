/**
 * Original CQDP mark: one query node branching into three decoding paths, of which
 * one is drawn solid. It depicts a controlled choice among decoding paths; it does
 * not imply that a learned controller exists (that is Phase 7).
 */
export function LogoMark({ size = 24, className }: { size?: number; className?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className={className}
    >
      <rect width="32" height="32" rx="7" className="fill-[var(--accent)]" />
      <path d="M7 16h6" stroke="var(--on-accent)" strokeWidth="2.4" strokeLinecap="round" />
      <path
        d="M13 16c3 0 4-6 8-6h4"
        stroke="var(--on-accent)"
        strokeOpacity=".45"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <path
        d="M13 16c3 0 4 6 8 6h4"
        stroke="var(--on-accent)"
        strokeOpacity=".45"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <path d="M13 16h12" stroke="var(--on-accent)" strokeWidth="2.4" strokeLinecap="round" />
      <circle cx="13" cy="16" r="2.6" fill="var(--on-accent)" />
    </svg>
  );
}

export function Wordmark({ collapsed = false }: { collapsed?: boolean }) {
  return (
    <span className="flex items-center gap-2.5" aria-label="CQDP Research Studio">
      <LogoMark size={26} />
      {!collapsed && (
        <span className="flex flex-col leading-none">
          <span className="text-[14px] font-semibold tracking-[0.04em] text-fg">CQDP</span>
          <span className="mt-1 text-[11px] text-fg-2">Research Studio</span>
        </span>
      )}
    </span>
  );
}
