import { ChevronRight, Info, Menu, Moon, PanelLeftClose, PanelLeftOpen, Sun } from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router";
import { ALL_NAV, NAV } from "@/app/nav";
import { Wordmark } from "@/components/brand/Logo";
import { Drawer } from "@/components/ui/Drawer";
import { Meta, Mono, Tip, cx } from "@/components/ui/primitives";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { useTheme } from "@/hooks/useTheme";
import { fmtSeconds, fmtTime, shortHash } from "@/services/format";
import { useHealth } from "@/services/queries";

function NavList({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  return (
    <nav aria-label="Primary" className="flex flex-col gap-5">
      {NAV.map((group) => (
        <div key={group.group}>
          {!collapsed && <p className="eyebrow mb-1.5 px-2.5">{group.group}</p>}
          {collapsed && <div className="mx-3 mb-2 border-t border-line" aria-hidden />}
          <ul className="flex flex-col gap-0.5">
            {group.items.map((item) => {
              const link = (
                <NavLink
                  to={item.to}
                  end={item.to === "/"}
                  onClick={onNavigate}
                  aria-label={collapsed ? item.label : undefined}
                  className={({ isActive }) =>
                    cx(
                      "group relative flex h-8 items-center gap-2.5 rounded-md text-[13px] transition-colors",
                      collapsed ? "justify-center px-0" : "px-2.5",
                      isActive ? "bg-surface-3 font-medium text-fg" : "text-fg-2 hover:bg-surface-2 hover:text-fg",
                    )
                  }
                >
                  {({ isActive }) => (
                    <>
                      {isActive && <span className="absolute inset-y-1.5 left-0 w-[2px] rounded-full bg-accent" aria-hidden />}
                      <item.icon className={cx("size-[15px] shrink-0", isActive ? "text-accent-fg" : "text-fg-3 group-hover:text-fg-2")} aria-hidden />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                    </>
                  )}
                </NavLink>
              );
              return (
                <li key={item.to}>
                  {collapsed ? (
                    <Tip side="right" label={item.label}>
                      {link}
                    </Tip>
                  ) : (
                    link
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function EnvironmentBlock({ collapsed }: { collapsed: boolean }) {
  const { data } = useHealth();
  if (collapsed || !data) return null;
  const live = data.live;
  return (
    <div className="space-y-2 border-t border-line px-2.5 pt-3 text-[11.5px] leading-snug text-fg-2">
      <p className="eyebrow">Environment</p>
      <div className="flex justify-between gap-2">
        <span>Model</span>
        <span className="truncate text-fg" title={live.repo_id ? `${live.repo_id}@${live.revision}` : undefined}>
          {live.repo_id ? "Qwen2.5-0.5B (demo)" : "disabled"}
        </span>
      </div>
      <div className="flex justify-between gap-2">
        <span>Runtime</span>
        <span className="mono text-fg">{live.device ? `${live.device} · ${live.dtype}` : "—"}</span>
      </div>
      <div className="flex justify-between gap-2">
        <span>Artifacts</span>
        <span className="text-fg">{data.verification ? `Verified · ${data.verification.passed}/${data.verification.total}` : "not verified"}</span>
      </div>
    </div>
  );
}

/** Compact system information: product version, model, artifacts and timestamps. */
function AboutDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const { data } = useHealth();
  const live = data?.live;
  return (
    <Drawer open={open} onOpenChange={onOpenChange} title="About CQDP Research Studio" description="Version and system information for this installation." width="w-[min(420px,100vw)]">
      <div className="space-y-5 text-[12.5px]">
        <Meta
          columns={1}
          items={[
            ["Version", <span key="v">{data ? `${data.version} · ${data.release}` : "—"}</span>],
            ["Backend", <span key="b">{data ? `${data.recorded.runs ?? 0} recorded runs, ${data.recorded.evaluations ?? 0} evaluations loaded` : "offline"}</span>],
            [
              "Artifact verification",
              <span key="a">{data?.verification ? `${data.verification.passed}/${data.verification.total} checks passed · ${fmtTime(data.verification.written_at)}` : "not run"}</span>,
            ],
            ["Model", <Mono key="m" className="break-all">{live?.repo_id ? `${live.repo_id}@${shortHash(live.revision, 12)}` : "live inference disabled"}</Mono>],
            ["Runtime", <span key="r">{live?.device ? `${live.device} · ${live.dtype}` : "—"}</span>],
            ["Model loading time", <span key="l">{live?.load_s != null ? fmtSeconds(live.load_s) : "not loaded yet"}</span>],
            ["Model loaded", <span key="la">{fmtTime(live?.loaded_at)}</span>],
          ]}
        />
        <p className="leading-relaxed text-fg-2">
          A research preview for a university final-year project. Results are exploratory; factuality and hallucination are not evaluated yet. See Methodology for the validation scope.
        </p>
      </div>
    </Drawer>
  );
}

function ConnectionStatus() {
  const { data, isError, isPending } = useHealth();
  const state = isPending ? "checking" : isError ? "offline" : data?.recorded.available ? "connected" : "degraded";
  const label = {
    checking: "Connecting",
    offline: "Backend offline",
    connected: "Backend connected",
    degraded: "Artifacts unavailable",
  }[state];
  const hint = isError
    ? "Start the API with `uv run cqdp studio serve`."
    : data && !data.recorded.available
      ? data.recorded.reason ?? ""
      : data
        ? `API ${data.version}; ${data.recorded.runs} runs and ${data.recorded.evaluations} evaluations loaded`
        : "";
  return (
    <Tip label={hint || label}>
      <span
        tabIndex={0}
        role="status"
        aria-live="polite"
        className="inline-flex h-7 items-center gap-2 rounded-md border border-line px-2.5 text-[12px] text-fg-2"
      >
        <span
          className={cx(
            "size-1.5 rounded-full",
            state === "connected" && "bg-ok",
            state === "degraded" && "bg-warn",
            state === "offline" && "bg-err",
            state === "checking" && "bg-fg-3",
          )}
          aria-hidden
        />
        <span className="hidden sm:inline">{label}</span>
      </span>
    </Tip>
  );
}

export function AppShell() {
  const { theme, toggle } = useTheme();
  const location = useLocation();
  const isDesktop = useMediaQuery("(min-width: 1024px)");
  const isMobile = !useMediaQuery("(min-width: 768px)");
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("cqdp-sidebar") === "collapsed");
  const [mobileOpen, setMobileOpen] = useState(false);
  const rail = !isDesktop || collapsed;
  const current = ALL_NAV.find((n) => (n.to === "/" ? location.pathname === "/" : location.pathname.startsWith(n.to)));
  const [about, setAbout] = useState(false);

  useEffect(() => {
    localStorage.setItem("cqdp-sidebar", collapsed ? "collapsed" : "expanded");
  }, [collapsed]);

  useEffect(() => {
    document.title = current ? `${current.label} · CQDP Research Studio` : "CQDP Research Studio";
  }, [current]);

  return (
    <div className="flex min-h-dvh">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2">
        Skip to content
      </a>
      {!isMobile && (
        <aside
          className={cx(
            "sticky top-0 flex h-dvh shrink-0 flex-col border-r border-line bg-surface-2/60 py-4 transition-[width] duration-150",
            rail ? "w-[56px] px-2" : "w-[232px] px-3",
          )}
          aria-label="Sidebar"
        >
          <div className={cx("mb-6 flex items-center", rail ? "justify-center" : "justify-between px-1")}>
            <NavLink to="/" aria-label="CQDP Research Studio home" className="rounded-md">
              <Wordmark collapsed={rail} />
            </NavLink>
          </div>
          <div className="scroll-thin min-h-0 flex-1 overflow-y-auto">
            <NavList collapsed={rail} />
          </div>
          <EnvironmentBlock collapsed={rail} />
          {isDesktop && (
            <div className={cx("mt-3 flex", rail ? "justify-center" : "px-1")}>
              <Tip side="right" label={collapsed ? "Expand sidebar" : "Collapse sidebar"}>
                <button
                  type="button"
                  onClick={() => setCollapsed((c) => !c)}
                  className="inline-flex h-7 items-center gap-2 rounded-md px-1.5 text-[12px] text-fg-3 hover:bg-surface-3 hover:text-fg"
                  aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                  aria-expanded={!collapsed}
                >
                  {collapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
                  {!collapsed && <span>Collapse</span>}
                </button>
              </Tip>
            </div>
          )}
        </aside>
      )}

      {isMobile && (
        <Drawer open={mobileOpen} onOpenChange={setMobileOpen} title={<Wordmark />} side="left" width="w-[272px]">
          <NavList collapsed={false} onNavigate={() => setMobileOpen(false)} />
          <div className="mt-6">
            <EnvironmentBlock collapsed={false} />
          </div>
        </Drawer>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-12 items-center gap-3 border-b border-line bg-bg px-4 md:px-6">
          {isMobile && (
            <button type="button" className="-ml-1 rounded-md p-1.5 text-fg-2 hover:bg-surface-2" onClick={() => setMobileOpen(true)} aria-label="Open navigation">
              <Menu className="size-4" />
            </button>
          )}
          <nav aria-label="Breadcrumb" className="min-w-0 flex-1">
            <ol className="flex items-center gap-1.5 text-[13px]">
              <li className="hidden text-fg-3 sm:block">Studio</li>
              <li className="hidden text-fg-3 sm:block" aria-hidden>
                <ChevronRight className="size-3.5" />
              </li>
              <li className="truncate font-medium text-fg" aria-current="page">
                {current?.label ?? "Not found"}
              </li>
            </ol>
          </nav>
          <ConnectionStatus />
          <Tip label="About and system information">
            <button
              type="button"
              onClick={() => setAbout(true)}
              className="inline-flex size-7 items-center justify-center rounded-md border border-line text-fg-2 hover:bg-surface-2 hover:text-fg"
              aria-label="About CQDP Research Studio"
            >
              <Info className="size-3.5" />
            </button>
          </Tip>
          <Tip label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}>
            <button
              type="button"
              onClick={toggle}
              className="inline-flex size-7 items-center justify-center rounded-md border border-line text-fg-2 hover:bg-surface-2 hover:text-fg"
              aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            >
              {theme === "dark" ? <Sun className="size-3.5" /> : <Moon className="size-3.5" />}
            </button>
          </Tip>
        </header>
        <AboutDialog open={about} onOpenChange={setAbout} />
        <main id="main" className="mx-auto w-full max-w-[1360px] min-w-0 flex-1 px-4 pb-16 pt-6 md:px-8 md:pt-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
