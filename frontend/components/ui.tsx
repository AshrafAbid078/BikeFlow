import type { ReactNode } from 'react';
import { AlertCircle, ArrowUpRight, ChartNoAxesColumn } from 'lucide-react';
import type { Resource } from '@/lib/use-resource';
import type { DateRange } from '@/lib/api';

export function Panel({ title, description, action, children, className = '' }: {
  title: string; description?: ReactNode; action?: ReactNode; children: ReactNode; className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-heading">
        <div className="min-w-0"><h2>{title}</h2>{description && <p className="subtext">{description}</p>}</div>
        {action}
      </div>
      {children}
    </section>
  );
}

export function Loading({ label, chart = false }: { label: string; chart?: boolean }) {
  return (
    <div className={`loading ${chart ? 'loading-chart' : ''}`} role="status" aria-busy="true">
      <span>{label}</span><span className="skeleton" aria-hidden="true" />
    </div>
  );
}

export function Failure({ message, retry, title = 'Could not load this view' }: { message: string; retry?: () => void; title?: string }) {
  return (
    <div className="state state-error" role="alert">
      <AlertCircle size={21} aria-hidden="true" />
      <div><strong>{title}</strong><p>{message}</p>{retry && <button className="button button-secondary" type="button" onClick={retry}>Try again</button>}</div>
    </div>
  );
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="state state-empty" role="status">
      <ChartNoAxesColumn size={22} aria-hidden="true" />
      <div><strong>{title}</strong>{children && <p>{children}</p>}{action && <div className="mt-3">{action}</div>}</div>
    </div>
  );
}

export function DataView<T>({ resource, label, children, chart = false }: {
  resource: Resource<T> & { retry: () => void }; label: string; chart?: boolean; children: (data: T) => ReactNode;
}) {
  if (resource.status === 'error') return <Failure message={resource.error.message} retry={resource.retry} />;
  if (resource.status === 'ready') return children(resource.data);
  return <Loading label={label} chart={chart} />;
}

export function SourceLink({ href, children }: { href: string; children: ReactNode }) {
  return <a className="text-link inline-flex items-center gap-1" href={href}>{children}<ArrowUpRight size={15} aria-hidden="true" /></a>;
}

export function FormError({ id, message }: { id: string; message: string }) {
  return message ? <p id={id} role="alert" className="form-error">{message}</p> : null;
}

export function DateFields({ bounds, range, onChange, errorId }: {
  bounds: DateRange; range: DateRange; onChange: (range: DateRange) => void; errorId?: string;
}) {
  return (
    <>
      <label className="field"><span>Start date</span><input type="date" value={range.start} min={bounds.start} max={bounds.end}
        aria-describedby={errorId} aria-invalid={Boolean(errorId)} onChange={event => onChange({ ...range, start: event.target.value })} /></label>
      <label className="field"><span>End date</span><input type="date" value={range.end} min={bounds.start} max={bounds.end}
        aria-describedby={errorId} aria-invalid={Boolean(errorId)} onChange={event => onChange({ ...range, end: event.target.value })} /></label>
    </>
  );
}
