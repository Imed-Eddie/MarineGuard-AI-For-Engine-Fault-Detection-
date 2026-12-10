import { Suspense, lazy } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Download } from 'lucide-react';
import { apiGet, reportUrl } from '../api/client';
import { useAsync } from '../api/hooks';
import type { DiagnosisDetail, StageOut } from '../api/types';
import { ENGINE_PARTS, displayFaultType, partForFault } from '../components/engine/faultParts';
import {
  Badge,
  Notice,
  PageHeader,
  Panel,
  ResultBadge,
  Spinner,
  formatDateTime,
  primaryButton,
  secondaryButton,
  tableBodyClass,
  tableClass,
  tableFrameClass,
  tableHeadClass,
  tdClass,
  thClass,
  trHoverClass,
} from '../components/ui';

// Loaded on demand so three.js is only fetched when a fault part is shown.
const EngineViewer = lazy(() => import('../components/engine/EngineViewer'));

const OVERALL_LABEL: Record<string, string> = {
  complete: 'Complete',
  partial: 'Partial',
  model_unavailable: 'Model unavailable',
};

export default function DiagnosisResults() {
  const { id } = useParams();
  const numericId = Number(id);
  const valid = Number.isInteger(numericId) && numericId > 0;
  const { data, error, loading, reload } = useAsync(
    () => apiGet<DiagnosisDetail>(`/api/diagnoses/${numericId}`),
    [numericId],
  );
  const faultPart = partForFault(data?.stage2.fault_type);

  return (
    <>
      <Link to="/diagnoses" className="mb-4 inline-flex min-h-11 items-center gap-2 text-sm font-medium text-signal hover:underline">
        <ArrowLeft className="size-4" aria-hidden="true" />
        Back to history
      </Link>

      {!valid && <Notice tone="error">That diagnosis id is not valid.</Notice>}
      {valid && loading && <Spinner label="Loading diagnosis" />}
      {valid && error && (
        <Notice tone="error">
          {error}.{' '}
          <button type="button" onClick={reload} className="font-semibold underline underline-offset-2">
            Retry
          </button>
        </Notice>
      )}

      {valid && data && (
        <>
          <PageHeader
            title={data.label || `Diagnosis #${data.id}`}
            description={`${formatDateTime(data.created_at)} · ${data.source === 'csv' ? `CSV ${data.csv_filename ?? ''}${data.csv_row ? `, row ${data.csv_row}` : ''}` : 'Manual entry'}`}
            actions={
              <>
                <a href={reportUrl(data.id)} className={secondaryButton} download>
                  <Download className="size-4" aria-hidden="true" />
                  PDF report
                </a>
                <Link to="/diagnoses/new" className={primaryButton}>
                  New diagnosis
                </Link>
              </>
            }
          />

          <div className="flex flex-col gap-6">
            <section aria-label="Summary" className="grid gap-4 sm:grid-cols-3">
              <SummaryTile label="Result">
                <ResultBadge isAnomaly={data.stage1.is_anomaly} />
                <p className="mt-2 w-full text-sm text-muted">{describeResult(data.stage1.is_anomaly)}</p>
              </SummaryTile>
              <SummaryTile label="Overall status">
                <Badge tone={data.overall_status === 'complete' ? 'info' : 'neutral'}>
                  {OVERALL_LABEL[data.overall_status] ?? data.overall_status}
                </Badge>
              </SummaryTile>
              <SummaryTile label="Operating load">
                <span className="text-2xl font-semibold tabular-nums text-ink">{data.load_bin}%</span>
                <span className="ml-2 text-sm text-muted">Engine speed {data.engine_speed} rpm</span>
              </SummaryTile>
            </section>

            {data.stage1.is_anomaly === null && <Notice tone="error">{data.stage1.message}</Notice>}

            {data.stage1.is_anomaly === true && (
              <Panel title="Fault type">
                <p className="text-sm text-ink">{data.stage2.fault_type ? displayFaultType(data.stage2.fault_type) : 'Not available'}</p>
                <StageNote stage={data.stage2} />
                {faultPart && (
                  <div className="mt-4 flex flex-col gap-2">
                    <Suspense fallback={<Spinner label="Loading engine model" />}>
                      <EngineViewer highlight={faultPart} />
                    </Suspense>
                    <p className="text-sm text-muted">
                      Highlighted area: <span className="font-semibold text-ink">{ENGINE_PARTS[faultPart].label}</span>. Display only; it does not confirm the fault.
                    </p>
                  </div>
                )}
              </Panel>
            )}

            <Panel title="Sensor values" description={`${Object.keys(data.sensor_values).length} readings used for this diagnosis.`}>
              <div className={`${tableFrameClass} max-h-[480px] overflow-y-auto`}>
                <table className={tableClass}>
                  <thead className={`${tableHeadClass} sticky top-0 z-10`}>
                    <tr>
                      <th scope="col" className={thClass}>Sensor</th>
                      <th scope="col" className={`${thClass} text-right`}>Value</th>
                    </tr>
                  </thead>
                  <tbody className={tableBodyClass}>
                    {Object.entries(data.sensor_values).map(([name, value]) => (
                      <tr key={name} className={trHoverClass}>
                        <td className={tdClass}>{name}</td>
                        <td className={`${tdClass} text-right tabular-nums`}>{value}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
          </div>
        </>
      )}
    </>
  );
}

function describeResult(isAnomaly: boolean | null): string {
  if (isAnomaly === null) return 'No result could be produced for this reading.';
  return isAnomaly
    ? 'The readings differ from normal engine behaviour for this operating load. Inspect the engine.'
    : 'No abnormal engine behaviour was found for this operating load.';
}

function SummaryTile({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="mg-rise rounded-2xl border border-line bg-panel p-5 shadow-card">
      <p className="text-sm font-medium text-muted">{label}</p>
      <div className="mt-2 flex flex-wrap items-center">{children}</div>
    </div>
  );
}

function StageNote({ stage }: { stage: StageOut }) {
  return <p className="mt-2 text-sm text-muted [overflow-wrap:anywhere]">{stage.message}</p>;
}
