import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Search } from 'lucide-react';
import { apiGet } from '../api/client';
import { useAsync } from '../api/hooks';
import type { PaginatedDiagnoses } from '../api/types';
import { displayFaultType } from '../components/engine/faultParts';
import {
  EmptyState,
  Notice,
  Pagination,
  PageHeader,
  Panel,
  ResultBadge,
  Spinner,
  fieldLabelClass,
  formatDateTime,
  inputClass,
  tableBodyClass,
  tableClass,
  tableFrameClass,
  tableHeadClass,
  tdClass,
  thClass,
  trHoverClass,
} from '../components/ui';

const PAGE_SIZE = 10;

type ResultFilter = 'all' | 'anomaly' | 'normal' | 'unavailable';

export default function DiagnosisHistory() {
  const [query, setQuery] = useState('');
  const [result, setResult] = useState<ResultFilter>('all');
  const [faultType, setFaultType] = useState('');
  const [page, setPage] = useState(1);

  const { data, error, loading, reload } = useAsync(
    () =>
      apiGet<PaginatedDiagnoses>('/api/diagnoses', {
        q: query.trim() || undefined,
        result,
        fault_type: faultType.trim() || undefined,
        page,
        page_size: PAGE_SIZE,
      }),
    [query, result, faultType, page],
  );

  function changeFilter<T>(setter: (v: T) => void) {
    return (value: T) => {
      setter(value);
      setPage(1);
    };
  }

  return (
    <>
      <PageHeader title="Diagnosis history" description="Search and filter stored diagnoses. Newest first." />

      <Panel className="mb-6">
        <form role="search" className="grid gap-4 md:grid-cols-[2fr_1fr_1fr]" onSubmit={(e) => e.preventDefault()}>
          <div>
            <label htmlFor="history-q" className={fieldLabelClass}>
              Search
            </label>
            <div className="relative">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden="true" />
              <input
                id="history-q"
                type="search"
                className={`${inputClass} pl-10`}
                placeholder="Label, fault type or id"
                value={query}
                onChange={(e) => changeFilter(setQuery)(e.target.value)}
              />
            </div>
          </div>
          <div>
            <label htmlFor="history-result" className={fieldLabelClass}>
              Result
            </label>
            <select
              id="history-result"
              className={inputClass}
              value={result}
              onChange={(e) => changeFilter(setResult)(e.target.value as ResultFilter)}
            >
              <option value="all">All results</option>
              <option value="anomaly">ABNORMAL</option>
              <option value="normal">NORMAL</option>
              <option value="unavailable">Model unavailable</option>
            </select>
          </div>
          <div>
            <label htmlFor="history-fault" className={fieldLabelClass}>
              Fault type
            </label>
            <input
              id="history-fault"
              className={inputClass}
              placeholder="Exact fault type"
              value={faultType}
              onChange={(e) => changeFilter(setFaultType)(e.target.value)}
            />
          </div>
        </form>
      </Panel>

      {loading && <Spinner label="Loading diagnoses" />}
      {error && (
        <Notice tone="error">
          Could not load diagnoses: {error}.{' '}
          <button type="button" onClick={reload} className="font-semibold underline underline-offset-2">
            Retry
          </button>
        </Notice>
      )}

      {data && !loading && (
        <Panel>
          {data.items.length === 0 ? (
            <EmptyState title="No diagnoses match these filters">
              Clear the filters or <Link to="/diagnoses/new" className="font-semibold underline">run a new diagnosis</Link>.
            </EmptyState>
          ) : (
            <div className={tableFrameClass}>
              <table className={`${tableClass} min-w-[640px]`}>
                <caption className="sr-only">Stored diagnoses</caption>
                <thead className={tableHeadClass}>
                  <tr>
                    <th scope="col" className={thClass}>Date</th>
                    <th scope="col" className={thClass}>Label</th>
                    <th scope="col" className={thClass}>Source</th>
                    <th scope="col" className={thClass}>Load</th>
                    <th scope="col" className={thClass}>Result</th>
                    <th scope="col" className={thClass}>Fault type</th>
                    <th scope="col" className={thClass}><span className="sr-only">Open</span></th>
                  </tr>
                </thead>
                <tbody className={tableBodyClass}>
                  {data.items.map((item) => (
                    <tr key={item.id} className={trHoverClass}>
                      <td className={`${tdClass} whitespace-nowrap text-muted`}>{formatDateTime(item.created_at)}</td>
                      <td className={`${tdClass} font-medium`}>{item.label || `#${item.id}`}</td>
                      <td className={`${tdClass} capitalize`}>{item.source}</td>
                      <td className={`${tdClass} tabular-nums`}>{item.load_bin}%</td>
                      <td className={tdClass}><ResultBadge isAnomaly={item.is_anomaly} /></td>
                      <td className={tdClass}>{item.fault_type ? displayFaultType(item.fault_type) : <span className="text-muted">Not available</span>}</td>
                      <td className={`${tdClass} text-right`}>
                        <Link to={`/diagnoses/${item.id}`} className="inline-flex min-h-11 items-center font-semibold text-signal hover:text-signal-strong hover:underline">
                          View<span className="sr-only"> diagnosis {item.id}</span>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage} />
        </Panel>
      )}
    </>
  );
}
