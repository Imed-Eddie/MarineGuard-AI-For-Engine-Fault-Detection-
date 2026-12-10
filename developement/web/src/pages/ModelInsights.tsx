import { Link } from 'react-router-dom';
import { apiGet } from '../api/client';
import { useAsync } from '../api/hooks';
import type { ModelInfo, ModelStatus } from '../api/types';
import { Badge, EmptyState, Notice, PageHeader, Panel, Spinner, secondaryButton } from '../components/ui';

export default function ModelInsights() {
  const models = useAsync(() => apiGet<ModelInfo[]>('/api/models'), []);
  const status = useAsync(() => apiGet<ModelStatus[]>('/api/models/status'), []);

  const loading = models.loading || status.loading;
  const error = models.error ?? status.error;

  return (
    <>
      <PageHeader
        title="Model insights"
        description="Which models the diagnosis pipeline uses and whether each one is available."
        actions={
          <Link to="/models/evaluation" className={secondaryButton}>
            Model test page
          </Link>
        }
      />

      {loading && <Spinner label="Loading model information" />}
      {error && (
        <Notice tone="error">
          Could not load model information: {error}.{' '}
          <button
            type="button"
            className="font-semibold underline underline-offset-2"
            onClick={() => {
              models.reload();
              status.reload();
            }}
          >
            Retry
          </button>
        </Notice>
      )}

      {models.data && status.data && (
        <div className="flex flex-col gap-6">
          <section aria-label="Pipeline status" className="grid grid-cols-[minmax(0,1fr)] gap-4 md:grid-cols-[repeat(2,minmax(0,1fr))]">
            {status.data.map((s) => (
              <Panel key={s.stage} title={s.name}>
                <Badge tone={s.status === 'available' ? 'normal' : 'neutral'}>
                  {s.status === 'available' ? 'Available' : 'Unavailable'}
                </Badge>
                <p className="mt-3 text-sm text-muted [overflow-wrap:anywhere]">{s.message}</p>
              </Panel>
            ))}
          </section>

          {models.data.length === 0 && <EmptyState title="No models registered" />}

          {models.data.map((model) => (
            <Panel key={model.id} title={model.name} description={model.summary}>
              <div className="flex flex-wrap gap-2 text-xs">
                <Badge tone="info">{model.stage.replace(/_/g, ' ')}</Badge>
                <Badge tone={model.status === 'available' ? 'normal' : 'neutral'}>{model.status}</Badge>
              </div>
              <p className="mt-4 break-all rounded-lg border border-line bg-canvas/60 px-3 py-2 font-mono text-xs text-muted">
                {model.source}
              </p>
            </Panel>
          ))}
        </div>
      )}
    </>
  );
}
