import { Suspense, lazy } from 'react';
import { Link } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ArrowRight, Plus, Ship } from 'lucide-react';
import { apiGet } from '../api/client';
import { useAsync } from '../api/hooks';
import type { DashboardSummary } from '../api/types';
import { ENGINE_PARTS, displayFaultType, partForFault, type EnginePartId } from '../components/engine/faultParts';
import { Badge, EmptyState, Notice, Panel, ResultBadge, Spinner, StatTile, formatDateTime, onDarkPrimaryButton, onDarkSecondaryButton } from '../components/ui';

const CHART = {
  grid: '#c5d0d0',
  tick: '#56697c',
  cursor: 'rgb(232 84 30 / 0.08)',
  bar: '#e8541e',
  barAlt: '#567f91',
};
const TOOLTIP_STYLE = { background: '#061626', border: '1px solid #1f4061', borderRadius: 8, color: '#eef6fa' };
const TICK = { fill: CHART.tick, fontSize: 12 };
const ScrollShipBackground = lazy(() => import('../components/engine/ScrollShipBackground'));

/** Two layered swells meeting the page colour, so the hero flows into the content below. */
function WaveDivider() {
  const wave =
    'M0 20 Q 25 0 50 20 T 100 20 T 150 20 T 200 20 T 250 20 T 300 20 T 350 20 T 400 20 V 40 H 0 Z';
  return (
    <div aria-hidden="true" className="relative h-16 w-full overflow-hidden text-canvas">
      <svg className="mg-wave-track absolute bottom-0 h-full w-[200%] text-signal/10" viewBox="0 0 400 40" preserveAspectRatio="none">
        <path d={wave} fill="currentColor" />
      </svg>
      <svg className="mg-wave-track-slow absolute bottom-0 h-3/4 w-[200%] text-brass/10" viewBox="0 0 400 40" preserveAspectRatio="none">
        <path d={wave} fill="currentColor" />
      </svg>
      <svg className="absolute bottom-0 h-1/2 w-full text-canvas" viewBox="0 0 400 40" preserveAspectRatio="none">
        <path d={wave} fill="currentColor" />
      </svg>
    </div>
  );
}

export default function Dashboard() {
  const { data, error, loading, reload } = useAsync(() => apiGet<DashboardSummary>('/api/dashboard/summary'), []);
  const latestPart: EnginePartId | null =
    data?.recent.map((item) => partForFault(item.fault_type)).find((part) => part !== null) ?? null;

  return (
    <>
      <section id="home-hero" aria-labelledby="home-title" className="mg-scan relative mb-10 overflow-hidden bg-[radial-gradient(ellipse_at_78%_0%,rgb(94_234_212/0.26),transparent_55%),radial-gradient(ellipse_at_0%_100%,rgb(226_189_116/0.12),transparent_50%),linear-gradient(180deg,rgb(2_11_21/0.72),rgb(6_22_38/0.78))] text-on-deep">
        <Suspense fallback={null}>
          <ScrollShipBackground />
        </Suspense>
        <div aria-hidden="true" className="mg-grid pointer-events-none absolute inset-0 [mask-image:linear-gradient(180deg,transparent,#000_30%,#000_70%,transparent)]" />
        <div aria-hidden="true" className="pointer-events-none absolute -right-28 -top-28 size-96 rounded-full bg-signal/10 blur-3xl" />
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-14 sm:px-6 sm:py-16 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:px-8 lg:py-20">
          <div className="mg-rise flex min-w-0 flex-col gap-5 lg:col-span-1">
            <p className="inline-flex w-fit items-center gap-2 rounded-md border border-on-deep-accent/30 bg-on-deep-accent/10 px-3 py-1 font-mono text-[11px] uppercase tracking-[0.14em] text-on-deep-accent">
              <Ship className="size-4" aria-hidden="true" />
              MARINE DIESEL / MATSUI IRON WORKS · MU323DGSC
            </p>
            <h1 id="home-title" className="font-display text-5xl font-semibold leading-[1.02] tracking-tight text-on-deep sm:text-6xl lg:text-7xl">
              Guard what moves you.
            </h1>
            <p className="max-w-prose text-base text-on-deep-muted sm:text-lg">
              Marine intelligence for the long watch. Detect unusual engine behavior, investigate likely fault areas, and support better informed maintenance decisions.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link to="/diagnoses/new" className={onDarkPrimaryButton}>
                <Plus className="size-4" aria-hidden="true" />
                New diagnosis
              </Link>
              <Link to="/diagnoses" className={onDarkSecondaryButton}>
                View history
                <ArrowRight className="size-4" aria-hidden="true" />
              </Link>
            </div>
            {latestPart && (
              <p className="mt-2 max-w-md border-l-2 border-on-deep-accent bg-deep/20 px-4 py-3 text-sm text-on-deep-muted backdrop-blur-sm">
                Latest classified area: <span className="font-semibold text-on-deep">{ENGINE_PARTS[latestPart].label}</span>. Display only, not a diagnosis.
              </p>
            )}
          </div>
        </div>
        <WaveDivider />
      </section>

      {loading && <Spinner label="Loading summary" />}
      {error && (
        <Notice tone="error">
          Could not load the dashboard: {error}.{' '}
          <button type="button" onClick={reload} className="font-semibold underline underline-offset-2">
            Retry
          </button>
        </Notice>
      )}

      {data && (
        <div className="flex flex-col gap-6">
          <section aria-label="Totals" className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatTile label="Diagnoses stored" value={data.totals.diagnoses} />
            <StatTile label="ABNORMAL results" value={data.totals.anomalies} />
            <StatTile label="NORMAL results" value={data.totals.normal} />
            <StatTile
              label="Model unavailable"
              value={data.totals.model_unavailable}
              hint="Stage 1 produced no result"
            />
          </section>

          <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-2">
            <Panel title="Diagnoses by operating load" description="Load bins derived from Engine Speed (40, 60, 75, 85%).">
              {data.load_distribution.length === 0 ? (
                <EmptyState title="No diagnoses yet" />
              ) : (
                <div className="h-64" role="img" aria-label="Bar chart of diagnoses per load bin">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.load_distribution.map((d) => ({ load: `${d.load}%`, count: d.count }))}>
                      <CartesianGrid strokeDasharray="3 3" stroke={CHART.grid} vertical={false} />
                      <XAxis dataKey="load" tick={TICK} />
                      <YAxis allowDecimals={false} tick={TICK} />
                      <Tooltip cursor={{ fill: CHART.cursor }} contentStyle={TOOLTIP_STYLE} labelStyle={{ color: CHART.tick }} itemStyle={{ color: '#e9f3fa' }} />
                      <Bar dataKey="count" name="Diagnoses" fill={CHART.bar} radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Panel>

            <Panel
              title="Fault types"
              description="ML estimates from Stage 2 for ABNORMAL results. Not validated for real-world diagnosis."
            >
              {data.fault_distribution.length === 0 ? (
                <EmptyState title="No fault types recorded">
                  {data.totals.awaiting_fault_type > 0
                    ? `${data.totals.awaiting_fault_type} ABNORMAL result(s) are awaiting fault classification.`
                    : 'Fault types appear here after ABNORMAL results are classified.'}
                </EmptyState>
              ) : (
                <div className="h-64" role="img" aria-label="Bar chart of recorded fault types">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.fault_distribution.map((d) => ({ fault: displayFaultType(d.fault_type), count: d.count }))} layout="vertical">
                      <CartesianGrid strokeDasharray="3 3" stroke={CHART.grid} horizontal={false} />
                      <XAxis type="number" allowDecimals={false} tick={TICK} />
                      <YAxis type="category" dataKey="fault" width={160} tick={TICK} />
                      <Tooltip cursor={{ fill: CHART.cursor }} contentStyle={TOOLTIP_STYLE} labelStyle={{ color: CHART.tick }} itemStyle={{ color: '#e9f3fa' }} />
                      <Bar dataKey="count" name="Diagnoses" fill={CHART.barAlt} radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Panel>
          </div>

          <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-3">
            <Panel title="Recent diagnoses" className="lg:col-span-2">
              {data.recent.length === 0 ? (
                <EmptyState title="No diagnoses recorded">
                  Run a manual diagnosis or import a CSV batch to see results here.
                </EmptyState>
              ) : (
                <ul className="divide-y divide-line">
                  {data.recent.map((item) => (
                    <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                      <div className="min-w-0">
                        <Link
                          to={`/diagnoses/${item.id}`}
                          className="font-medium text-ink underline-offset-2 hover:text-signal hover:underline"
                        >
                          {item.label || `Diagnosis #${item.id}`}
                        </Link>
                        <p className="text-xs text-muted">
                          {formatDateTime(item.created_at)} · {item.load_bin}% load · {item.source}
                        </p>
                      </div>
                      <ResultBadge isAnomaly={item.is_anomaly} />
                    </li>
                  ))}
                </ul>
              )}
            </Panel>

            <Panel title="Model status">
              <ul className="flex flex-col gap-4">
                {data.models.map((model) => (
                  <li key={model.stage} className="flex flex-col gap-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-medium text-ink">{model.name}</span>
                      <Badge tone={model.status === 'available' ? 'normal' : 'neutral'}>
                        {model.status === 'available' ? 'Available' : 'Unavailable'}
                      </Badge>
                    </div>
                    <p className="break-words text-xs text-muted [overflow-wrap:anywhere]">{model.message}</p>
                  </li>
                ))}
              </ul>
            </Panel>
          </div>
        </div>
      )}
    </>
  );
}
