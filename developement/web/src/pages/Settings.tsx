import { ExternalLink, RefreshCw } from 'lucide-react';
import { API_BASE_URL, API_DOCS_URL, apiGet } from '../api/client';
import { useAsync } from '../api/hooks';
import type { FeatureSchema, Health } from '../api/types';
import { Badge, Notice, PageHeader, Panel, Spinner, primaryButton, secondaryButton } from '../components/ui';

export default function Settings() {
  const health = useAsync(() => apiGet<Health>('/api/health'), []);
  const schema = useAsync(() => apiGet<FeatureSchema>('/api/features'), []);

  return (
    <>
      <PageHeader title="Settings" description="Connection details for this web app and the diagnosis API." />

      <div className="flex flex-col gap-6">
        <Panel title="API connection" description="Set VITE_API_URL in web/.env to point the app at a different backend. Restart the dev server after changing it.">
          <dl className="grid grid-cols-[minmax(0,1fr)] gap-4 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wider text-muted">Base URL</dt>
              <dd className="mt-1 break-all font-mono text-ink">{API_BASE_URL || 'Same-origin via Vite API proxy'}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wider text-muted">Database</dt>
              <dd className="mt-1">
                {health.loading && <Spinner label="Checking" />}
                {health.data && (
                  <Badge tone={health.data.database === 'ok' ? 'normal' : 'anomaly'}>
                    {health.data.database === 'ok' ? 'Connected' : 'Unreachable'}
                  </Badge>
                )}
                {health.error && <span className="text-alert">Backend unreachable</span>}
              </dd>
            </div>
          </dl>
          <div className="mt-6 flex flex-wrap gap-3">
            <button type="button" className={secondaryButton} onClick={health.reload}>
              <RefreshCw className="size-4" aria-hidden="true" />
              Check again
            </button>
            <a href={API_DOCS_URL} target="_blank" rel="noreferrer" className={primaryButton}>
              <ExternalLink className="size-4" aria-hidden="true" />
              API documentation
            </a>
          </div>
          {health.error && (
            <div className="mt-4">
              <Notice tone="error">
                {health.error}. Start the backend with <code className="font-mono">uvicorn app.main:create_app --factory</code>.
              </Notice>
            </div>
          )}
        </Panel>

        <Panel
          title="Sensor schema"
          description="The manual form and CSV import use these sensor names. They come from the dataset reference file and variable dictionary."
        >
          {schema.loading && <Spinner label="Loading schema" />}
          {schema.error && <Notice tone="error">Could not load the schema: {schema.error}.</Notice>}
          {schema.data && (
            <>
              <p className="text-sm text-ink">
                {schema.data.feature_count} sensors · source: <span className="font-mono text-xs [overflow-wrap:anywhere]">{schema.data.source}</span>
              </p>
              <details className="mt-4">
                <summary className="inline-flex min-h-11 cursor-pointer items-center font-semibold text-signal">
                  Show all sensors
                </summary>
                <ul className="mt-2 grid gap-1 text-sm sm:grid-cols-2">
                  {schema.data.features.map((f) => (
                    <li key={f.name} className="text-ink">
                      {f.name} <span className="text-muted">({f.unit || 'unitless'})</span>
                    </li>
                  ))}
                </ul>
              </details>
            </>
          )}
        </Panel>
      </div>
    </>
  );
}
