import { Link } from 'react-router-dom';
import { PageHeader } from '../components/ui';

export default function NotFound() {
  return (
    <>
      <PageHeader title="Page not found" description="This page is off the chart. It may have moved, or the link may be wrong." />
      <div className="mg-rise relative overflow-hidden rounded-2xl border border-line bg-panel px-6 py-16 text-center shadow-card">
        <p aria-hidden="true" className="font-display text-8xl font-semibold leading-none text-brass/80 sm:text-9xl">
          404
        </p>
        <p className="mt-6 text-sm text-muted">Check the address, or head back to the dashboard.</p>
        <Link
          to="/"
          className="mt-6 inline-flex min-h-11 items-center justify-center rounded-lg bg-signal px-5 text-sm font-semibold text-deep shadow-sm transition-colors hover:bg-signal-strong"
        >
          Return to the dashboard
        </Link>
      </div>
    </>
  );
}
