import { useRef, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, FlaskConical } from 'lucide-react';
import { ApiError, apiGet, apiUpload } from '../api/client';
import { useAsync } from '../api/hooks';
import type {
  EvaluationDetail,
  EvaluationMetrics,
  EvaluationSummary,
  EvaluationValidationDetail,
  ModelStatus,
} from '../api/types';
import {
  Badge,
  EmptyState,
  Notice,
  PageHeader,
  Panel,
  Spinner,
  fieldLabelClass,
  formatDateTime,
  inputClass,
  primaryButton,
  tableBodyClass,
  tableClass,
  tableFrameClass,
  tableHeadClass,
  tdClass,
  thClass,
  trHoverClass,
} from '../components/ui';

const PREDICTION_PREVIEW_ROWS = 200;

export default function ModelEvaluation() {
  const status = useAsync(() => apiGet<ModelStatus[]>('/api/models/status'), []);
  const history = useAsync(() => apiGet<EvaluationSummary[]>('/api/evaluations'), []);
  const [current, setCurrent] = useState<EvaluationDetail | null>(null);
  const [openingId, setOpeningId] = useState<number | null>(null);
  const [openError, setOpenError] = useState<string | null>(null);

  const modelStatus = status.data?.find((s) => s.stage === 'anomaly_detection') ?? null;
  const available = modelStatus?.status === 'available';

  async function openEvaluation(id: number) {
    setOpeningId(id);
    setOpenError(null);
    try {
      setCurrent(await apiGet<EvaluationDetail>(`/api/evaluations/${id}`));
    } catch (err) {
      setOpenError(err instanceof Error ? err.message : 'Could not open this test run.');
    } finally {
      setOpeningId(null);
    }
  }

  return (
    <>
      <Link to="/models" className="mb-4 inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-signal hover:text-signal-strong hover:underline">
        <ArrowLeft className="size-4" aria-hidden="true" />
        Back to model insights
      </Link>
      <PageHeader
        title="Model test page"
        description="Upload a labelled CSV to run the production Model 1 models on it. Test runs are kept separate from diagnoses and never create diagnosis records."
      />

      {status.loading && <Spinner label="Checking model status" />}
      {status.error && <Notice tone="error">Could not check model status: {status.error}.</Notice>}
      {modelStatus && !available && <Notice tone="error">Model 1 is unavailable: {modelStatus.message}</Notice>}
      <div className="mb-6">
        <Notice tone="info">
          The model is not a general fault detector. Its detection depends on the fault type: it flags clogged injector nozzles reliably but misses most turbine degradation rows. See ml/test_data/README.md for per-fault rates.
        </Notice>
      </div>

      <div className="flex flex-col gap-6">
        <UploadPanel available={available} onCompleted={(result) => { setCurrent(result); history.reload(); }} />

        {current && <ResultPanel evaluation={current} />}

        <Panel title="Past test runs" description="Test runs saved by this app.">
          {history.loading && <Spinner label="Loading test runs" />}
          {history.error && <Notice tone="error">Could not load test runs: {history.error}.</Notice>}
          {openError && <div className="mb-3"><Notice tone="error">{openError}</Notice></div>}
          {history.data && history.data.length === 0 && <EmptyState title="No test runs yet">Upload a labelled CSV above.</EmptyState>}
          {history.data && history.data.length > 0 && (
            <div className={tableFrameClass}>
              <table className={`${tableClass} min-w-[520px]`}>
                <thead className={tableHeadClass}>
                  <tr>
                    <th scope="col" className={thClass}>Date</th>
                    <th scope="col" className={thClass}>File</th>
                    <th scope="col" className={`${thClass} text-right`}>Rows</th>
                    <th scope="col" className={`${thClass} text-right`}><span className="sr-only">Action</span></th>
                  </tr>
                </thead>
                <tbody className={tableBodyClass}>
                  {history.data.map((run) => (
                    <tr key={run.id} className={trHoverClass}>
                      <td className={`${tdClass} whitespace-nowrap text-muted`}>{formatDateTime(run.created_at)}</td>
                      <td className={`${tdClass} [overflow-wrap:anywhere]`}>{run.filename}</td>
                      <td className={`${tdClass} text-right tabular-nums`}>{run.total_rows.toLocaleString('en-US')}</td>
                      <td className={`${tdClass} text-right`}>
                        <button
                          type="button"
                          onClick={() => openEvaluation(run.id)}
                          disabled={openingId !== null}
                          className="min-h-11 rounded-md px-3 font-semibold text-signal hover:text-signal-strong hover:underline disabled:opacity-50"
                        >
                          {openingId === run.id ? 'Opening…' : 'Open'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      </div>
    </>
  );
}

function UploadPanel({ available, onCompleted }: { available: boolean; onCompleted: (result: EvaluationDetail) => void }) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [details, setDetails] = useState<EvaluationValidationDetail | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError(null);
    setDetails(null);
    try {
      onCompleted(await apiUpload<EvaluationDetail>('/api/evaluations/model1/csv', file));
      setFile(null);
      if (inputRef.current) inputRef.current.value = '';
    } catch (err) {
      if (err instanceof ApiError && err.detail && typeof err.detail === 'object' && 'invalid_rows' in err.detail) {
        setDetails(err.detail as EvaluationValidationDetail);
      } else {
        setError(err instanceof Error ? err.message : 'The test run failed.');
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <Panel
      title="Run a CSV test"
      description="Columns: the 59 required Model 1 sensor inputs, load (40, 60, 75 or 85) and label (0 for NORMAL, 1 for ABNORMAL). Four Model 2-only sensors are optional. Up to 5,000 rows."
    >
      <form onSubmit={onSubmit} className="flex flex-col gap-4 sm:flex-row sm:items-end">
        <div className="min-w-0 flex-1">
          <label htmlFor="evaluation-file" className={fieldLabelClass}>
            Labelled test CSV
          </label>
          <input
            id="evaluation-file"
            ref={inputRef}
            type="file"
            accept=".csv,text/csv"
            disabled={!available || busy}
            className={`${inputClass} file:mr-3 file:min-h-9 file:rounded-md file:border-0 file:bg-raised file:px-3 file:font-semibold file:text-ink`}
            onChange={(e) => {
              setFile(e.target.files?.[0] ?? null);
              setError(null);
              setDetails(null);
            }}
          />
        </div>
        <button type="submit" className={primaryButton} disabled={!available || !file || busy}>
          <FlaskConical className="size-4" aria-hidden="true" />
          {busy ? 'Running…' : 'Run test'}
        </button>
      </form>

      {busy && <div className="mt-4"><Spinner label="Running the production models on the rows" /></div>}
      {error && <div className="mt-4"><Notice tone="error">{error}</Notice></div>}

      {details && (
        <div className="mt-4 rounded-xl border border-alert/30 bg-alert-50 p-4 text-sm text-alert" role="alert">
          <p className="font-semibold">{details.message}</p>
          {details.file_errors.length > 0 && (
            <ul className="mt-2 list-disc space-y-1 pl-5">
              {details.file_errors.map((e) => (
                <li key={e}>{e}</li>
              ))}
            </ul>
          )}
          {details.missing_columns.length > 0 && (
            <p className="mt-2 [overflow-wrap:anywhere]">Missing columns: {details.missing_columns.join(', ')}</p>
          )}
          {details.errors.length > 0 && (
            <ul className="mt-3 space-y-1">
              <li className="font-semibold">{details.invalid_rows} invalid row(s). First {details.errors.length} shown:</li>
              {details.errors.map((item) => (
                <li key={item.row}>
                  Row {item.row}: {item.errors.join('; ')}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </Panel>
  );
}

function pct(value: number | null): string {
  return value === null ? 'Not defined' : `${value.toFixed(2)}%`;
}

function Metric({ label, value }: { label: string; value: number | null }) {
  return (
    <div className="mg-rise min-w-0 rounded-xl border border-line bg-canvas/60 p-4">
      <dt className="text-xs font-semibold uppercase tracking-wider text-muted">{label}</dt>
      <dd className={`mt-2 font-display font-semibold tabular-nums ${value === null ? 'text-sm text-muted' : 'text-3xl text-ink'}`}>
        {pct(value)}
      </dd>
    </div>
  );
}

/** 2×2 grid. Correct calls (TN, TP) take the ok tint; errors (FP, FN) take the alert tint. */
function ConfusionMatrix({ metrics }: { metrics: EvaluationMetrics }) {
  const cell = 'flex min-h-20 flex-col items-center justify-center rounded-xl border p-4 text-center';
  const ok = `${cell} border-ok/25 bg-ok-50`;
  const bad = `${cell} border-alert/30 bg-alert-50`;
  return (
    <figure className="min-w-0">
      <figcaption className="mb-3 text-sm font-semibold text-ink">
        Confusion matrix <span className="font-normal text-muted">(actual label in rows, model result in columns)</span>
      </figcaption>
      <table className="w-full min-w-[320px] max-w-xl table-fixed border-separate border-spacing-2 text-sm tabular-nums">
        <thead className="text-xs font-semibold uppercase tracking-wider text-muted">
          <tr>
            <th scope="col" className="w-36" />
            <th scope="col" className="px-2 py-2 text-center">Predicted NORMAL</th>
            <th scope="col" className="px-2 py-2 text-center">Predicted ABNORMAL</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row" className="py-2 text-left text-sm font-semibold text-ink">Actual NORMAL</th>
            <td className={ok}>
              <span className="font-display text-3xl font-semibold text-ink">{metrics.tn}</span>
              <span className="text-xs text-muted">correct</span>
            </td>
            <td className={bad}>
              <span className="font-display text-3xl font-semibold text-ink">{metrics.fp}</span>
              <span className="text-xs text-muted">false alarm</span>
            </td>
          </tr>
          <tr>
            <th scope="row" className="py-2 text-left text-sm font-semibold text-ink">Actual ABNORMAL</th>
            <td className={bad}>
              <span className="font-display text-3xl font-semibold text-ink">{metrics.fn}</span>
              <span className="text-xs text-muted">missed</span>
            </td>
            <td className={ok}>
              <span className="font-display text-3xl font-semibold text-ink">{metrics.tp}</span>
              <span className="text-xs text-muted">correct</span>
            </td>
          </tr>
        </tbody>
      </table>
    </figure>
  );
}

function ResultPanel({ evaluation }: { evaluation: EvaluationDetail }) {
  const shown = evaluation.predictions.slice(0, PREDICTION_PREVIEW_ROWS);
  const c = evaluation.combined;
  return (
    <section aria-label="Test result" className="flex flex-col gap-6">
      <Notice tone="info">{evaluation.test_note}</Notice>

      <Panel
        title={`Test run ${evaluation.id}: ${evaluation.filename}`}
        description={`${formatDateTime(evaluation.created_at)} · ${evaluation.total_rows.toLocaleString('en-US')} rows`}
      >
        <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Metric label="Accuracy" value={c.accuracy} />
          <Metric label="Precision" value={c.precision} />
          <Metric label="Recall" value={c.recall} />
          <Metric label="Specificity" value={c.specificity} />
        </dl>
        <div className="mt-8">
          <ConfusionMatrix metrics={c} />
        </div>
      </Panel>

      <Panel title="Per operating load">
        <div className={tableFrameClass}>
          <table className={`${tableClass} min-w-[520px]`}>
            <thead className={tableHeadClass}>
              <tr>
                <th scope="col" className={thClass}>Load</th>
                <th scope="col" className={`${thClass} text-right`}>Rows</th>
                <th scope="col" className={`${thClass} text-right`}>Accuracy</th>
                <th scope="col" className={`${thClass} text-right`}>Precision</th>
                <th scope="col" className={`${thClass} text-right`}>Recall</th>
                <th scope="col" className={`${thClass} text-right`}>Specificity</th>
              </tr>
            </thead>
            <tbody className={`${tableBodyClass} tabular-nums`}>
              {evaluation.per_load.map((m) => (
                <tr key={m.load} className={trHoverClass}>
                  <td className={`${tdClass} font-semibold`}>{m.load}%</td>
                  <td className={`${tdClass} text-right`}>{m.total}</td>
                  <td className={`${tdClass} text-right`}>{pct(m.accuracy)}</td>
                  <td className={`${tdClass} text-right`}>{pct(m.precision)}</td>
                  <td className={`${tdClass} text-right`}>{pct(m.recall)}</td>
                  <td className={`${tdClass} text-right`}>{pct(m.specificity)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel
        title="Row results"
        description={`Showing ${shown.length} of ${evaluation.predictions.length} rows. Actual and model results use NORMAL or ABNORMAL.`}
      >
        <div className={`${tableFrameClass} max-h-[480px] overflow-y-auto`}>
          <table className={`${tableClass} min-w-[480px]`}>
            <thead className={`${tableHeadClass} sticky top-0 z-10`}>
              <tr>
                <th scope="col" className={thClass}>Row</th>
                <th scope="col" className={thClass}>Load</th>
                <th scope="col" className={thClass}>Actual</th>
                <th scope="col" className={thClass}>Model result</th>
                <th scope="col" className={thClass}>Match</th>
              </tr>
            </thead>
            <tbody className={tableBodyClass}>
              {shown.map((p) => (
                <tr key={p.row} className={trHoverClass}>
                  <td className={`${tdClass} tabular-nums`}>{p.row}</td>
                  <td className={tdClass}>{p.load}%</td>
                  <td className={tdClass}>{p.truth === 1 ? 'ABNORMAL' : 'NORMAL'}</td>
                  <td className={tdClass}>{p.predicted === 1 ? 'ABNORMAL' : 'NORMAL'}</td>
                  <td className={tdClass}>
                    <Badge tone={p.correct ? 'normal' : 'anomaly'}>{p.correct ? 'Match' : 'Mismatch'}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </section>
  );
}
