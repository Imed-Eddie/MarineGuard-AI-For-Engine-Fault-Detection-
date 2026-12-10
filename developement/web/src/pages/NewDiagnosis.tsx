import { useMemo, useRef, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, FileUp, Send } from 'lucide-react';
import { apiGet, apiPost, apiUpload, ApiError } from '../api/client';
import { useAsync } from '../api/hooks';
import type { CsvImportResult, CsvValidation, DiagnosisDetail, FeatureSchema } from '../api/types';
import {
  Badge,
  Notice,
  PageHeader,
  Panel,
  Spinner,
  fieldLabelClass,
  inputClass,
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

type Tab = 'manual' | 'csv';

export default function NewDiagnosis() {
  const [tab, setTab] = useState<Tab>('manual');
  return (
    <>
      <PageHeader
        title="New diagnosis"
        description="Enter sensor readings manually or upload a CSV batch. Every row is checked before anything is stored."
      />
      <div role="tablist" aria-label="Input method" className="mb-6 inline-flex rounded-xl border border-line bg-panel p-1 shadow-card">
        {(
          [
            ['manual', 'Manual entry'],
            ['csv', 'CSV upload'],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            id={`tab-${value}`}
            role="tab"
            type="button"
            aria-selected={tab === value}
            aria-controls={`panel-${value}`}
            onClick={() => setTab(value)}
            className={`min-h-11 rounded-lg px-5 text-sm font-semibold transition-colors ${
              tab === value ? 'bg-signal text-deep shadow-sm' : 'text-muted hover:text-ink'
            }`}
          >
            {label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === 'manual' ? <ManualForm /> : <CsvUpload />}
      </div>
    </>
  );
}

function ManualForm() {
  const navigate = useNavigate();
  const schema = useAsync(() => apiGet<FeatureSchema>('/api/features'), []);
  const [label, setLabel] = useState('');
  const [values, setValues] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const requiredFeatures = useMemo(
    () => schema.data?.features.filter((feature) => feature.required_for_model1) ?? [],
    [schema.data],
  );
  const optionalFeatures = useMemo(
    () => schema.data?.features.filter((feature) => !feature.required_for_model1) ?? [],
    [schema.data],
  );
  const groups = useMemo(() => groupByCategory(requiredFeatures), [requiredFeatures]);
  const requiredFilled = requiredFeatures.filter((feature) => values[feature.name]?.trim()).length;
  const optionalFilled = optionalFeatures.filter((feature) => values[feature.name]?.trim()).length;

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!schema.data) return;
    setError(null);
    const missing = requiredFeatures.filter((f) => !values[f.name]?.trim()).map((f) => f.name);
    if (missing.length > 0) {
      setError(`${missing.length} sensor value(s) are still empty. The first is "${missing[0]}".`);
      document.getElementById(sensorId(missing[0]))?.focus();
      return;
    }
    const sensors: Record<string, number> = {};
    for (const f of schema.data.features) {
      const raw = values[f.name]?.trim();
      if (!raw && !f.required_for_model1) continue;
      const n = Number(raw);
      if (!Number.isFinite(n)) {
        setError(`"${f.name}" must be a number.`);
        document.getElementById(sensorId(f.name))?.focus();
        return;
      }
      sensors[f.name] = n;
    }
    setSubmitting(true);
    try {
      const created = await apiPost<DiagnosisDetail>('/api/diagnoses', { label: label.trim() || null, sensors });
      navigate(`/diagnoses/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiError || err instanceof Error ? err.message : 'Diagnosis failed.');
    } finally {
      setSubmitting(false);
    }
  }

  if (schema.loading) return <Spinner label="Loading sensor list" />;
  if (schema.error || !schema.data) {
    return (
      <Notice tone="error">
        Could not load the sensor list: {schema.error}.{' '}
        <button type="button" onClick={schema.reload} className="font-semibold underline underline-offset-2">
          Retry
        </button>
      </Notice>
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-6">
      <Panel title="Diagnosis details">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="label" className={fieldLabelClass}>
              Label <span className="font-normal text-muted">(optional)</span>
            </label>
            <input
              id="label"
              className={inputClass}
              maxLength={120}
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="e.g. Test run, port trial"
            />
          </div>
          <div className="flex items-end">
            <p className="text-sm text-muted" aria-live="polite">
              {requiredFilled} of {schema.data.model1_required_count} required values entered · {optionalFilled} optional added
            </p>
          </div>
        </div>
      </Panel>

      {error && <Notice tone="error">{error}</Notice>}

      {groups.map(([category, features]) => (
        <Panel key={category} title={category} description={`${features.length} required Model 1 sensor(s)`}>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {features.map((f) => (
              <div key={f.name}>
                <label htmlFor={sensorId(f.name)} className={fieldLabelClass}>
                  {f.name} <span className="font-normal text-muted">({f.unit || 'unitless'})</span>
                </label>
                <input
                  id={sensorId(f.name)}
                  type="number"
                  step="any"
                  inputMode="decimal"
                  className={inputClass}
                  value={values[f.name] ?? ''}
                  onChange={(e) => setValues((prev) => ({ ...prev, [f.name]: e.target.value }))}
                  aria-required="true"
                  required
                />
              </div>
            ))}
          </div>
        </Panel>
      ))}

      {optionalFeatures.length > 0 && (
        <details className="rounded-2xl border border-line bg-panel p-5 shadow-card">
          <summary className="min-h-11 cursor-pointer list-none font-display text-xl font-semibold text-ink [&::-webkit-details-marker]:hidden">
            Optional fields for fault diagnosis <span className="ml-2 font-sans text-sm font-medium text-muted">{optionalFeatures.length}</span>
          </summary>
          <p className="mt-2 max-w-3xl text-sm text-muted">
            Model 1 does not use these four sensors. Model 2 can use values you provide; if left blank, it fills them from its training medians.
          </p>
          <div className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {optionalFeatures.map((feature) => (
              <div key={feature.name} className="min-w-0">
                <label htmlFor={sensorId(feature.name)} className={fieldLabelClass}>
                  {feature.name} <span className="font-normal text-muted">({feature.unit || 'unitless'} · optional)</span>
                </label>
                <input
                  id={sensorId(feature.name)}
                  type="number"
                  step="any"
                  inputMode="decimal"
                  className={inputClass}
                  value={values[feature.name] ?? ''}
                  onChange={(e) => setValues((prev) => ({ ...prev, [feature.name]: e.target.value }))}
                />
              </div>
            ))}
          </div>
        </details>
      )}

      <div className="sticky bottom-0 flex flex-wrap items-center justify-end gap-3 border-t border-line bg-canvas/95 py-4 backdrop-blur">
        <button
          type="button"
          className={secondaryButton}
          onClick={() => {
            setValues({});
            setError(null);
          }}
        >
          Clear all
        </button>
        <button type="submit" className={primaryButton} disabled={submitting}>
          <Send className="size-4" aria-hidden="true" />
          {submitting ? 'Running diagnosis…' : 'Run diagnosis'}
        </button>
      </div>
    </form>
  );
}

function CsvUpload() {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [validation, setValidation] = useState<CsvValidation | null>(null);
  const [imported, setImported] = useState<CsvImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<'validate' | 'import' | null>(null);

  async function validate() {
    if (!file) return;
    setBusy('validate');
    setError(null);
    setImported(null);
    try {
      setValidation(await apiUpload<CsvValidation>('/api/diagnoses/csv/validate', file));
    } catch (err) {
      setValidation(null);
      setError(err instanceof Error ? err.message : 'Validation failed.');
    } finally {
      setBusy(null);
    }
  }

  async function importRows() {
    if (!file) return;
    setBusy('import');
    setError(null);
    try {
      setImported(await apiUpload<CsvImportResult>('/api/diagnoses/csv', file));
      setValidation(null);
      setFile(null);
      if (inputRef.current) inputRef.current.value = '';
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Import failed.');
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <Panel
        title="Upload a CSV batch"
      description="Required: the 59 Model 1 sensor columns. Four Model 2-only sensor columns are optional. Extra columns, including label and load, are ignored. Labelled test files belong on the Model test page."
      >
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end">
          <div className="flex-1">
            <label htmlFor="csv-file" className={fieldLabelClass}>
              CSV file
            </label>
            <input
              id="csv-file"
              ref={inputRef}
              type="file"
              accept=".csv,text/csv"
              className="block min-h-11 w-full text-sm text-ink file:mr-3 file:min-h-11 file:rounded-lg file:border-0 file:bg-raised file:px-4 file:font-semibold file:text-ink hover:file:bg-line"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null);
                setValidation(null);
                setImported(null);
                setError(null);
              }}
            />
          </div>
          <button type="button" className={secondaryButton} onClick={validate} disabled={!file || busy !== null}>
            <FileUp className="size-4" aria-hidden="true" />
            {busy === 'validate' ? 'Checking…' : 'Check file'}
          </button>
        </div>
      </Panel>

      {error && <Notice tone="error">{error}</Notice>}

      {imported && (
        <Notice>
          <p className="font-semibold">
            <CheckCircle2 className="mr-1 inline size-4" aria-hidden="true" />
            Imported {imported.created} row(s).
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <button
              type="button"
              className="font-semibold underline underline-offset-2"
              onClick={() => navigate('/diagnoses')}
            >
              View diagnosis history
            </button>
            {imported.ids.length === 1 && (
              <button
                type="button"
                className="font-semibold underline underline-offset-2"
                onClick={() => navigate(`/diagnoses/${imported.ids[0]}`)}
              >
                Open result
              </button>
            )}
          </div>
        </Notice>
      )}

      {busy === 'validate' && <Spinner label="Checking rows" />}

      {validation && (
        <Panel title={`Preview: ${validation.filename}`}>
          <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
            <Stat label="Rows" value={validation.total_rows} />
            <Stat label="Valid" value={validation.valid_rows} />
            <Stat label="Invalid" value={validation.invalid_rows} />
            <Stat label="Extra columns" value={validation.extra_columns.length} />
          </dl>

          {validation.missing_columns.length > 0 && (
            <div className="mt-4">
              <Notice tone="error">
                Missing columns: {validation.missing_columns.join(', ')}
              </Notice>
            </div>
          )}

          {validation.errors.length > 0 && (
            <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-alert">
              {validation.errors.map((e) => (
                <li key={e}>{e}</li>
              ))}
            </ul>
          )}

          {validation.preview.length > 0 && (
            <div className={`${tableFrameClass} mt-4`}>
              <table className={`${tableClass} min-w-[480px]`}>
                <caption className="sr-only">Row preview with validation status</caption>
                <thead className={tableHeadClass}>
                  <tr>
                    <th scope="col" className={thClass}>Row</th>
                    <th scope="col" className={thClass}>Status</th>
                    <th scope="col" className={thClass}>Engine speed (rpm)</th>
                    <th scope="col" className={thClass}>Load</th>
                    <th scope="col" className={thClass}>Errors</th>
                  </tr>
                </thead>
                <tbody className={tableBodyClass}>
                  {validation.preview.map((row) => (
                    <tr key={row.row} className={trHoverClass}>
                      <td className={`${tdClass} tabular-nums`}>{row.row}</td>
                      <td className={tdClass}>
                        <Badge tone={row.valid ? 'normal' : 'anomaly'}>{row.valid ? 'Valid' : 'Invalid'}</Badge>
                      </td>
                      <td className={`${tdClass} tabular-nums`}>{row.engine_speed ?? '—'}</td>
                      <td className={`${tdClass} tabular-nums`}>{row.load_bin ? `${row.load_bin}%` : '—'}</td>
                      <td className={`${tdClass} text-alert`}>{row.errors.join('; ')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted">
              {validation.can_import
                ? `Import ${validation.valid_rows} row(s) as diagnoses.`
                : 'Fix the problems above and upload the file again. Import is blocked until the whole file is valid.'}
            </p>
            <button type="button" className={primaryButton} onClick={importRows} disabled={!validation.can_import || busy !== null}>
              {busy === 'import' ? 'Importing…' : 'Import and diagnose'}
            </button>
          </div>
        </Panel>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="min-w-0 rounded-xl border border-line bg-canvas/60 p-4">
      <dt className="text-xs font-semibold uppercase tracking-wider text-muted">{label}</dt>
      <dd className="mt-2 font-display text-3xl font-semibold tabular-nums text-ink">{value}</dd>
    </div>
  );
}

function sensorId(name: string): string {
  return `sensor-${name.replace(/[^a-zA-Z0-9]+/g, '-').toLowerCase()}`;
}

function groupByCategory(features: FeatureSchema['features']): [string, FeatureSchema['features']][] {
  const groups = new Map<string, FeatureSchema['features']>();
  features.forEach((feature) => groups.set(feature.category, [...(groups.get(feature.category) ?? []), feature]));
  return [...groups.entries()];
}
