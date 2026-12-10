import { useEffect, useState, type ReactNode } from 'react';
import { ChevronLeft, ChevronRight, CircleAlert, Info } from 'lucide-react';

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <header className="mg-rise relative mb-8 flex min-w-0 flex-col gap-4 border-b border-line pb-6 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0 flex-1">
        <h1 className="break-words font-display text-4xl font-semibold tracking-tight text-ink sm:text-5xl">{title}</h1>
        <span className="mg-rule mt-3 block h-px w-16" aria-hidden="true" />
        {description && <p className="mt-3 max-w-3xl break-words text-base text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-3">{actions}</div>}
    </header>
  );
}

export function Panel({
  title,
  description,
  children,
  className = '',
}: {
  title?: string;
  description?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`min-w-0 rounded-2xl border border-line/80 bg-panel/82 p-6 shadow-card backdrop-blur-md ${className}`}>
      {title && <h2 className="font-display text-2xl font-semibold text-ink">{title}</h2>}
      {description && <p className="mt-1 text-sm text-muted">{description}</p>}
      <div className={title || description ? 'mt-5' : ''}>{children}</div>
    </section>
  );
}

function prefersReducedMotion(): boolean {
  return typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true;
}

/** Eases a number up to its target. Users who prefer reduced motion get the final value at once. */
export function useCountUp(target: number, duration = 900): number {
  const [value, setValue] = useState(() => (prefersReducedMotion() ? target : 0));
  useEffect(() => {
    if (prefersReducedMotion()) {
      setValue(target);
      return;
    }
    let frame = 0;
    const start = performance.now();
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      setValue(Math.round(target * (1 - Math.pow(1 - t, 3))));
      if (t < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [target, duration]);
  return value;
}

export function StatTile({ label, value, hint }: { label: string; value: number | string; hint?: string }) {
  const counted = useCountUp(typeof value === 'number' ? value : 0);
  return (
    <div className="mg-rise min-w-0 rounded-2xl border border-line/80 bg-panel/80 p-5 shadow-card backdrop-blur-md">
      <p className="text-sm font-medium text-muted">{label}</p>
      <p className="mt-2 font-display text-4xl font-semibold tabular-nums text-ink">
        {typeof value === 'number' ? counted : value}
      </p>
      {hint && <p className="mt-1 text-xs text-subtle">{hint}</p>}
    </div>
  );
}

const TONES = {
  neutral: 'bg-raised text-muted ring-line',
  normal: 'bg-ok-50 text-ok ring-ok/25',
  anomaly: 'bg-alert-50 text-alert ring-alert/30',
  info: 'bg-signal/10 text-signal ring-signal/25',
} as const;

export function Badge({ tone = 'neutral', children }: { tone?: keyof typeof TONES; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${TONES[tone]}`}>
      {children}
    </span>
  );
}

export function Notice({ tone = 'info', children }: { tone?: 'info' | 'error'; children: ReactNode }) {
  const styles =
    tone === 'error' ? 'border-alert/30 bg-alert-50 text-alert' : 'border-signal/30 bg-signal/5 text-ink';
  const Icon = tone === 'error' ? CircleAlert : Info;
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={`flex gap-3 rounded-xl border px-4 py-3 text-sm ${styles}`}
    >
      <Icon className={`mt-0.5 size-4 shrink-0 ${tone === 'error' ? 'text-alert' : 'text-signal'}`} aria-hidden="true" />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-line bg-canvas/75 px-6 py-10 text-center backdrop-blur-sm">
      <p className="font-semibold text-ink">{title}</p>
      {children && <div className="mt-1 text-sm text-muted">{children}</div>}
    </div>
  );
}

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 py-8 text-sm text-muted">
      <span
        className="size-4 animate-spin rounded-full border-2 border-line border-t-signal motion-reduce:animate-none"
        aria-hidden="true"
      />
      {label}…
    </div>
  );
}

export function Pagination({
  page,
  pageSize,
  total,
  onChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onChange: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const btn =
    'inline-flex min-h-11 min-w-11 items-center justify-center rounded-lg border border-line bg-panel px-3 text-ink hover:border-signal hover:text-signal disabled:cursor-not-allowed disabled:opacity-50';
  return (
    <nav aria-label="Pagination" className="mt-5 flex flex-wrap items-center justify-between gap-3 text-sm text-muted">
      <span>
        Page {page} of {pages} · {total} total
      </span>
      <div className="flex gap-2">
        <button type="button" className={btn} onClick={() => onChange(page - 1)} disabled={page <= 1}>
          <ChevronLeft className="size-4" aria-hidden="true" />
          <span className="sr-only">Previous page</span>
        </button>
        <button type="button" className={btn} onClick={() => onChange(page + 1)} disabled={page >= pages}>
          <ChevronRight className="size-4" aria-hidden="true" />
          <span className="sr-only">Next page</span>
        </button>
      </div>
    </nav>
  );
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}

/** Shows only what the API reports. A null stage-1 result is never shown as normal or anomalous. */
export function ResultBadge({ isAnomaly }: { isAnomaly: boolean | null }) {
  if (isAnomaly === null) return <Badge tone="neutral">Model unavailable</Badge>;
  return isAnomaly ? <Badge tone="anomaly">ABNORMAL</Badge> : <Badge tone="normal">NORMAL</Badge>;
}

/** Form field caption above an input. */
export const fieldLabelClass = 'mb-1.5 block text-sm font-semibold text-ink';

/** Data tables sit in a rounded, hairline-bordered frame with a tinted header band. */
export const tableFrameClass = 'overflow-x-auto rounded-xl border border-line bg-canvas/40';
export const tableClass = 'w-full text-left text-sm';
export const tableHeadClass = 'border-b border-line bg-raised/60';
export const thClass = 'px-4 py-3 text-xs font-semibold uppercase tracking-wider text-muted';
export const tableBodyClass = 'divide-y divide-line';
export const tdClass = 'px-4 py-3 align-middle text-ink';
export const trHoverClass = 'transition-colors hover:bg-raised/50';

export const inputClass =
  'min-h-11 w-full rounded-lg border border-line bg-panel/85 px-3.5 py-2 text-base text-ink placeholder:text-subtle backdrop-blur-sm focus:border-signal focus:outline-none focus:ring-2 focus:ring-signal/30 sm:text-sm';

/** Buttons: solid teal for the main action, outlined for secondary, and on-navy variants for the hero band. */
export const primaryButton =
  'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-signal px-5 text-sm font-semibold text-deep shadow-sm transition-colors hover:bg-signal-strong disabled:cursor-not-allowed disabled:opacity-50';
export const secondaryButton =
  'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-line bg-panel px-5 text-sm font-semibold text-ink shadow-sm transition-colors hover:border-signal hover:text-signal disabled:cursor-not-allowed disabled:opacity-50';
export const onDarkPrimaryButton =
  'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-on-deep-accent px-5 text-sm font-semibold text-deep shadow-sm transition-colors hover:bg-ink';
export const onDarkSecondaryButton =
  'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-deep-line bg-transparent px-5 text-sm font-semibold text-on-deep transition-colors hover:border-on-deep-accent hover:text-on-deep-accent';
