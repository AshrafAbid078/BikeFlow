'use client';

import Link from 'next/link';
import { type FormEvent, useState } from 'react';
import { ChevronLeft, ChevronRight, Filter, RotateCcw } from 'lucide-react';
import { RevealButton, useReveal } from '@/components/reveal';
import { DataView, DateFields, Empty, FormError, Panel } from '@/components/ui';
import { api, type DateRange, type Summary } from '@/lib/api';
import { dateIssue, integer, number, timestampLabel } from '@/lib/format';
import { useResource } from '@/lib/use-resource';

function RowActions({ forecast }: { forecast: Summary }) {
  const stamp = timestampLabel(forecast.target_timestamp);
  return (
    <div className="history-actions">
      <RevealButton id={forecast.forecast_id} description={stamp} />
      <Link className="text-link history-link" aria-label={`View forecast for ${stamp}`} href={`/forecast?forecast_id=${forecast.forecast_id}`}>View forecast</Link>
      <Link className="text-link history-link" aria-label={`Explain forecast for ${stamp}`} href={`/explainability?forecast_id=${forecast.forecast_id}`}>Explain</Link>
    </div>
  );
}

function HistoryRow({ forecast }: { forecast: Summary }) {
  const { state } = useReveal(forecast.forecast_id);
  const data = state?.status === 'ready' ? state.data : null;
  return <tr>
    <th scope="row">{timestampLabel(forecast.target_timestamp)}</th>
    <td className="numeric">{number(forecast.prediction)}</td><td className="history-version">{forecast.model_version}</td>
    <td className="numeric">{data ? integer(data.actual) : 'Hidden'}</td>
    <td className="numeric">{data ? number(data.absolute_error) : '—'}</td>
    <td><RowActions forecast={forecast} /></td>
  </tr>;
}

function HistoryCard({ forecast }: { forecast: Summary }) {
  const { state } = useReveal(forecast.forecast_id);
  const data = state?.status === 'ready' ? state.data : null;
  return <li>
    <h3>{timestampLabel(forecast.target_timestamp)}</h3>
    <p className="subtext history-version">{forecast.model_version}</p>
    <dl className="fact-grid">
      <div><dt>Forecast</dt><dd>{number(forecast.prediction)} <small>rentals/hour</small></dd></div>
      <div><dt>Actual</dt><dd>{data ? <>{integer(data.actual)} <small>rentals/hour</small></> : 'Hidden'}</dd></div>
      {data && <div><dt>Absolute error</dt><dd>{number(data.absolute_error)} <small>rentals/hour</small></dd></div>}
    </dl>
    <RowActions forecast={forecast} />
  </li>;
}

function HistoryWorkspace({ bounds, versions }: { bounds: DateRange; versions: string[] }) {
  const [draft, setDraft] = useState(bounds);
  const [version, setVersion] = useState('');
  const [issue, setIssue] = useState('');
  const [applied, setApplied] = useState<Partial<DateRange> & { model_version?: string }>({});
  const [page, setPage] = useState(1);
  const list = useResource(api.forecasts({ ...applied, page }));
  const filtered = Boolean(applied.model_version || (applied.start && applied.start !== bounds.start) || (applied.end && applied.end !== bounds.end));

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const problem = dateIssue(draft.start, draft.end, bounds);
    setIssue(problem);
    if (problem) return;
    setApplied({ ...draft, model_version: version || undefined });
    setPage(1);
  }

  function reset() {
    setDraft(bounds);
    setVersion('');
    setIssue('');
    setApplied({});
    setPage(1);
  }

  return (
    <div className="board">
      <Panel title="Filter saved forecasts" description="Dates refer to the forecast target hour. Reveal choices apply to this tab." className="span-12">
        <form className="filter-form" onSubmit={apply} noValidate>
          <DateFields bounds={bounds} range={draft} onChange={setDraft} errorId={issue ? 'history-date-error' : undefined} />
          <label className="field"><span>Model version</span><select value={version} onChange={event => setVersion(event.target.value)}>
            <option value="">All model versions</option>{versions.map(item => <option key={item}>{item}</option>)}
          </select></label>
          <div className="filter-actions"><button type="submit" className="button button-primary"><Filter size={16} aria-hidden="true" /> Apply filters</button>
            <button type="button" className="button button-secondary" onClick={reset}><RotateCcw size={15} aria-hidden="true" /> Reset</button></div>
          <FormError id="history-date-error" message={issue} />
        </form>
      </Panel>
      <Panel title="Saved forecasts" description="Newest first · target hours use the dataset-local clock" className="span-12">
        <DataView resource={list} label="Loading saved forecasts…">{data => {
          const totalPages = Math.max(1, Math.ceil(data.total / data.page_size));
          if (!data.items.length && page === 1) return filtered
            ? <Empty title="No forecasts match these filters" action={<button type="button" className="button button-secondary" onClick={reset}>Clear filters</button>}>Try a different target range or model version.</Empty>
            : <Empty title="No forecasts have been saved" action={<Link href="/forecast" className="button button-primary">Go to Forecast</Link>}>Saved forecasts from this demo will appear here.</Empty>;

          return <>
            {data.items.length ? <>
              <div className="table-scroll history-table" role="region" tabIndex={0} aria-label="Saved forecasts table">
                <table className="data-table">
                  <thead><tr><th scope="col">Target hour</th><th scope="col" className="numeric">Forecast (rentals/hour)</th>
                    <th scope="col">Model version</th><th scope="col" className="numeric">Actual (rentals/hour)</th>
                    <th scope="col" className="numeric">Absolute error (rentals/hour)</th><th scope="col">Actions</th></tr></thead>
                  <tbody>{data.items.map(item => <HistoryRow key={item.forecast_id} forecast={item} />)}</tbody>
                </table>
              </div>
              <ul className="history-cards" aria-label="Saved forecasts list">{data.items.map(item => <HistoryCard key={item.forecast_id} forecast={item} />)}</ul>
            </> : <Empty title="No forecasts on this page">Return to the previous page.</Empty>}
            <div className="pagination">
              <span role="status">Page {integer(data.page)} of {integer(totalPages)} · {integer(data.total)} saved forecasts</span>
              <div><button type="button" className="button button-secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                <ChevronLeft size={16} aria-hidden="true" /> Previous</button>
                <button type="button" className="button button-secondary" disabled={page >= totalPages} onClick={() => setPage(page + 1)}>
                  Next <ChevronRight size={16} aria-hidden="true" /></button></div>
            </div>
          </>;
        }}</DataView>
      </Panel>
    </div>
  );
}

export default function HistoryPage() {
  const dataset = useResource(api.dataset);
  const comparisons = useResource(api.models);
  return <DataView resource={dataset} label="Loading the replay period…">{info => (
    <DataView resource={comparisons} label="Loading model versions…">{data => <HistoryWorkspace bounds={info.replay} versions={data.versions} />}</DataView>
  )}</DataView>;
}
