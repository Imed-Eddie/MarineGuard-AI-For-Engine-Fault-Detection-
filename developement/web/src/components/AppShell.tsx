import { NavLink, Outlet, Link, useLocation } from 'react-router-dom';
import { Activity, ChevronDown, ClipboardList, FilePlus2, Gauge, Menu, Settings as SettingsIcon, Ship } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
}

const NAV: NavItem[] = [
  { to: '/', label: 'Home', icon: Gauge, end: true },
  { to: '/diagnoses/new', label: 'New diagnosis', icon: FilePlus2 },
  { to: '/diagnoses', label: 'History', icon: ClipboardList, end: true },
  { to: '/models', label: 'Model insights', icon: Activity },
  { to: '/settings', label: 'Settings', icon: SettingsIcon },
];

function navClass({ isActive }: { isActive: boolean }) {
  return [
    'inline-flex min-h-11 items-center gap-2 rounded-lg px-3 text-sm font-medium transition-colors',
    isActive ? 'bg-signal/10 text-signal' : 'text-muted hover:bg-raised hover:text-ink',
  ].join(' ');
}

/** Desktop rail: numbered stations with a brass marker on the active one. */
function railClass({ isActive }: { isActive: boolean }) {
  return [
    'group relative flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium transition-colors',
    isActive ? 'bg-on-deep-accent/10 text-on-deep' : 'text-on-deep-muted hover:bg-deep-line/40 hover:text-on-deep',
  ].join(' ');
}

export default function AppShell() {
  const isHome = useLocation().pathname === '/';
  return (
    <div className="relative flex min-h-dvh min-w-0 overflow-x-clip">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-panel focus:px-3 focus:py-2 focus:text-ink"
      >
        Skip to content
      </a>

      <aside className="sticky top-0 z-20 hidden h-dvh w-64 shrink-0 flex-col justify-between border-r border-deep-line bg-deep px-4 py-6 text-on-deep lg:flex">
        <div className="flex flex-col gap-8">
          <Link to="/" className="flex min-w-0 items-center gap-3 rounded-lg px-1">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl border border-brass/40 bg-deep-line/40 text-brass">
              <Ship className="size-5" aria-hidden="true" />
            </span>
            <span className="min-w-0">
              <span className="block font-display text-xl font-semibold leading-tight tracking-wide">MarineGuard</span>
              <span className="block text-xs text-on-deep-muted">Engine fault diagnosis</span>
            </span>
          </Link>

          <nav aria-label="Main" className="flex flex-col gap-1">
            <p className="mb-2 px-3 font-mono text-[11px] uppercase tracking-[0.14em] text-on-deep-muted">Stations</p>
            {NAV.map(({ to, label, icon: Icon, end }, index) => (
              <NavLink key={to} to={to} end={end} className={railClass}>
                {({ isActive }) => (
                  <>
                    {isActive && <span aria-hidden="true" className="absolute inset-y-2 left-0 w-0.5 rounded-full bg-brass" />}
                    <span className="font-mono text-[11px] tabular-nums text-on-deep-muted">{String(index + 1).padStart(2, '0')}</span>
                    <Icon className="size-4 shrink-0" aria-hidden="true" />
                    <span className="truncate">{label}</span>
                  </>
                )}
              </NavLink>
            ))}
          </nav>
        </div>

        <p className="px-1 text-xs leading-relaxed text-on-deep-muted">
          Prototype for the ML mini project. Not an operational maintenance system.
        </p>
      </aside>

      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-40 border-b border-line bg-canvas/85 backdrop-blur-md lg:hidden">
          <div className="flex items-center justify-between gap-4 px-4 py-3 sm:px-6">
            <Link to="/" className="flex min-w-0 items-center gap-3 rounded-lg">
              <span className="flex size-10 shrink-0 items-center justify-center rounded-xl border border-brass/40 bg-deep text-brass">
                <Ship className="size-5" aria-hidden="true" />
              </span>
              <span className="min-w-0">
                <span className="block font-display text-xl font-semibold leading-tight tracking-wide text-ink">MarineGuard</span>
                <span className="block truncate text-xs text-muted">Engine fault diagnosis</span>
              </span>
            </Link>

            <details className="group relative">
              <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-lg border border-line bg-panel px-3 text-sm font-semibold text-ink hover:bg-raised [&::-webkit-details-marker]:hidden">
                <Menu className="size-5" aria-hidden="true" />
                Menu
                <ChevronDown className="size-4 transition-transform group-open:rotate-180" aria-hidden="true" />
              </summary>
              <nav
                aria-label="Main mobile"
                className="absolute right-0 z-50 mt-2 flex w-64 flex-col gap-1 rounded-xl border border-line bg-panel p-2 shadow-card"
              >
                {NAV.map(({ to, label, icon: Icon, end }) => (
                  <NavLink key={to} to={to} end={end} className={navClass}>
                    <Icon className="size-4" aria-hidden="true" />
                    {label}
                  </NavLink>
                ))}
              </nav>
            </details>
          </div>
        </header>

        <main id="main" className="min-w-0 flex-1 overflow-x-clip">
          {isHome ? (
            <Outlet />
          ) : (
            <div className="mx-auto w-full min-w-0 max-w-6xl px-4 py-8 sm:px-6 lg:px-10 lg:py-12">
              <Outlet />
            </div>
          )}
        </main>

        <footer className="bg-deep text-on-deep">
          <div className="mx-auto grid w-full min-w-0 max-w-6xl grid-cols-1 gap-8 px-4 py-12 sm:px-6 md:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)] lg:px-10">
            <div className="min-w-0">
              <p className="font-display text-2xl font-semibold">MarineGuard</p>
              <p className="mt-2 max-w-prose text-sm text-on-deep-muted">
                A decision-support tool for marine engine maintenance. It checks sensor readings for abnormal behaviour and
                estimates the likely fault area. It does not replace engine-room procedures, the manufacturer's manual, or
                the judgement of qualified engineers.
              </p>
            </div>
            <div className="min-w-0 text-sm">
              <p className="font-semibold">Important</p>
              <ul className="mt-2 flex flex-col gap-2 text-on-deep-muted">
                <li>Fault-type estimates are not validated for real-world diagnosis.</li>
                <li>The vessel render is illustrative and does not show the engine's internal components.</li>
                <li>Results from uploaded test files are in-sample and illustrative.</li>
              </ul>
            </div>
          </div>
          <div className="border-t border-deep-line">
            <p className="mx-auto max-w-6xl px-4 py-4 text-xs text-on-deep-muted sm:px-6 lg:px-10">
              MarineGuard prototype. Built for the ML mini project; not an operational maintenance system.
            </p>
          </div>
        </footer>
      </div>
    </div>
  );
}
