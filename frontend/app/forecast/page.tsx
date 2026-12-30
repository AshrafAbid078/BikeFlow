'use client';

import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { type FormEvent, Suspense, useEffect, useRef, useState } from 'react';
import { Activity, ArrowRight, Play } from 'lucide-react';
import { ChartTable, type ChartRow, comparisonColor, forecastColor, observedColor, type Series, SeriesChart } from '@/components/charts';
import { ActualValues, RevealButton, useReveal } from '@/components/reveal';
import { DataView, Empty, Failure, FormError, Loading, Panel } from '@/components/ui';
import { ApiError, api, createForecast, type DateRange, type Forecast } from '@/lib/api';
import { clockLabel, dateIssue, featureLabel, number, periodLabel, signed, timestampLabel, utcLabel } from '@/lib/format';
import { useResource } from '@/lib/use-resource';

type Run = { status: 'idle' | 'loading' } | { status: 'saved'; data: Forecast } | { status: 'error'; error: ApiError };

function storeForecastLink(id?: string) {
  const params = new URLSearchParams(window.location.search);
  if (id) params.set('forecast_id', id);
  else params.delete('forecast_id');
  window.history.replaceState(null, '', `/forecast${params.size ? `?${params}` : ''}`);
}

function Reasons({ forecast }: { forecast: Forecast }) {
  const explanation = forecast.explanation;
  const first = explanation.contributions.slice(0, 5);
  const rest = explanation.contributions.slice(5);
  return (
    <Panel title="Forecast drivers" description="Contributions to the raw forecast in rentals/hour" className="span-4 forecast-reasons"
      action={<Activity size={20} className="text-teal-700" aria-hidden="true" />}>
      {explanation.status === 'unavailable' ? <Empty title="Explanation unavailable">The forecast and recent history are available.</Empty> : (
        <dl className="driver-list">
          {first.map(item => <div key={item.feature}><dt>{featureLabel(item.feature)}</dt>
            <dd className={item.value < 0 ? 'text-amber-800' : 'text-teal-800'}>{explanation.method === 'lag' ? number(item.value) : signed(item.value)}</dd></div>)}
          {rest.length > 0 && <div><dt>Other contributions</dt><dd>{signed(rest.reduce((sum, item) => sum + item.value, 0))}</dd></div>}
        </dl>
      )}
      <Link href={`/explainability?forecast_id=${forecast.forecast_id}`} className="text-link mt-4 inline-flex items-center gap-1">View saved explanation <ArrowRight size={16} aria-hidden="true" /></Link>
    </Panel>
  );
}

function RecentHistory({ forecast }: { forecast: Forecast }) {
  const { state } = useReveal(forecast.forecast_id);
  const actual = state?.status === 'ready' ? state.data.actual : null;
  const rows: ChartRow[] = forecast.recent_history.map(row => ({
    label: timestampLabel(row.timestamp), tick: clockLabel(row.timestamp), observed: row.count, prediction: null, actual: null,
  }));
  rows.push({ label: timestampLabel(forecast.target_timestamp), tick: clockLabel(forecast.target_timestamp), observed: null, prediction: forecast.prediction, actual });
  const series: Series[] = [
    { key: 'observed', label: 'Prior observations', color: observedColor, marker: 'circle', whole: true },
    { key: 'prediction', label: 'Forecast', color: forecastColor, marker: 'diamond' },
  ];
  if (actual !== null) series.push({ key: 'actual', label: 'Recorded actual', color: comparisonColor, marker: 'circle', whole: true });
  const title = 'Previous 48 hours';
  return (
    <Panel title={title} description={`${timestampLabel(forecast.recent_history[0].timestamp)} to ${timestampLabel(forecast.target_timestamp)} · rentals/hour · dataset-local time`}
      className="span-8 forecast-history">
      <SeriesChart title={title} rows={rows} series={series} unit="rentals/hour" decimals />
      <p className="subtext">The forecast is shown at the target hour. Gaps indicate missing observations.</p>
      <ChartTable title={title} rows={rows} series={series} decimals />
    </Panel>
  );
}

function ForecastWorkspace({ bounds }: { bounds: DateRange }) {
  const params = useSearchParams();
  const urlId = params.get('forecast_id');
  const [discarded, setDiscarded] = useState<string | null>(null);
  const savedId = urlId === discarded ? null : urlId;
  const details = useResource(savedId ? api.forecast(savedId) : null);
  const [draft, setDraft] = useState<{ date: string; hour: string }>();
  const [run, setRun] = useState<Run>({ status: 'idle' });
  const [cooldown, setCooldown] = useState(0);
  const deadline = useRef(0);
  const operation = useRef<AbortController | null>(null);
  const forecast = run.status === 'saved' ? run.data : details.status === 'ready' ? details.data : null;
  const date = draft?.date ?? forecast?.target_timestamp.slice(0, 10) ?? bounds.start;
  const hour = draft?.hour ?? forecast?.target_timestamp ?? '';
  const issue = dateIssue(date, date, bounds);
  const eligible = useResource(issue ? null : api.eligible(date));
  const hours = eligible.status === 'ready' ? eligible.data.items : [];
  const chosen = hours.includes(hour) ? hour : '';
  const loading = run.status === 'loading' || Boolean(savedId && details.status === 'loading' && !forecast);
  const limited = cooldown > 0;

  useEffect(() => () => operation.current?.abort(), []);

  useEffect(() => {
    if (!limited) return;
    const timer = window.setInterval(() => setCooldown(Math.max(0, Math.ceil((deadline.current - Date.now()) / 1000))), 250);
    return () => window.clearInterval(timer);
  }, [limited]);

  function update(nextDate: string, nextHour: string) {
    operation.current?.abort();
    operation.current = null;
    setDraft({ date: nextDate, hour: nextHour });
    setRun({ status: 'idle' });
    setDiscarded(urlId);
    if (urlId) storeForecastLink();
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!chosen || operation.current || limited || issue) return;
    const controller = new AbortController();
    operation.current = controller;
    setRun({ status: 'loading' });
    try {
      const data = await createForecast(chosen, controller.signal);
      if (controller.signal.aborted) return;
      setDiscarded(null);
      setRun({ status: 'saved', data });
      storeForecastLink(data.forecast_id);
    } catch (error) {
      if (controller.signal.aborted) return;
      const failure = error instanceof ApiError ? error : new ApiError('INTERNAL_ERROR');
      setRun({ status: 'error', error: failure });
      if (failure.code === 'RATE_LIMITED') {
        deadline.current = Date.now() + Math.max(1, failure.retryAfter) * 1000;
        setCooldown(Math.max(1, failure.retryAfter));
      }
      if (failure.code === 'TARGET_UNAVAILABLE' || failure.code === 'INSUFFICIENT_HISTORY') {
        setDraft({ date, hour: '' });
        eligible.retry();
      }
    } finally {
      if (operation.current === controller) operation.current = null;
    }
  }

  return (
    <div className="board forecast-board">
      <Panel title="Choose an eligible hour" description={periodLabel(bounds)} className="span-4 forecast-controls">
        <form className="grid gap-3" onSubmit={submit} noValidate>
          <label className="field"><span>Replay date</span>
            <input type="date" value={date} min={bounds.start} max={bounds.end} onChange={event => update(event.target.value, '')}
              aria-invalid={Boolean(issue)} aria-describedby={issue ? 'forecast-date-error' : undefined} />
          </label>
          <FormError id="forecast-date-error" message={issue} />
          <label className="field"><span>Eligible hour</span>
            <select value={chosen} disabled={!hours.length || Boolean(issue)} onChange={event => update(date, event.target.value)}>
              <option value="">Choose an hour</option>{hours.map(item => <option key={item} value={item}>{clockLabel(item)}</option>)}
            </select>
          </label>
          {eligible.status === 'loading' && <p className="subtext" role="status">Checking eligible hours…</p>}
          {eligible.status === 'ready' && !hours.length && <p className="subtext" role="status">No eligible hours for this date. Choose another date.</p>}
          {eligible.status === 'error' && <Failure title="Hours unavailable" message={eligible.error.message} retry={eligible.retry} />}
          <button type="submit" className="button button-primary w-full" disabled={!chosen || loading || limited}>
            <Play size={16} fill="currentColor" aria-hidden="true" /> {run.status === 'loading' ? 'Running forecast…' : 'Run forecast'}
          </button>
          {limited && <p className="subtext" role="status">Try again in {cooldown} {cooldown === 1 ? 'second' : 'seconds'}.</p>}
          {run.status === 'error' && <p className="form-error" role="alert">{run.error.message}</p>}
          {!issue && <p className="subtext">Hours are on the dataset-local clock. Only hours with a recorded target and the required lag history are listed.</p>}
        </form>
      </Panel>

      <Panel title="Saved forecast" description={forecast ? timestampLabel(forecast.target_timestamp) : undefined} className="span-8 forecast-result">
        {forecast ? <>
          <div className="forecast-value"><strong data-value={forecast.prediction}>{number(forecast.prediction)}</strong><span>rentals/hour</span></div>
          <dl className="fact-grid forecast-facts">
            <div><dt>Simulated issue hour</dt><dd>{timestampLabel(forecast.issued_at)}</dd></div>
            <div><dt>Saved at</dt><dd>{utcLabel(forecast.created_at)}</dd></div>
            <div><dt>Model version</dt><dd>{forecast.model_version}</dd></div>
          </dl>
          <div className="forecast-reveal"><RevealButton id={forecast.forecast_id} /><ActualValues id={forecast.forecast_id} /></div>
        </> : loading ? <Loading label={run.status === 'loading' ? 'Saving the forecast…' : 'Loading the saved forecast…'} />
          : details.status === 'error' ? <Failure title="Saved forecast unavailable" message={details.error.message} retry={details.retry} />
          : <Empty title="Choose an hour to forecast">The forecast is saved before you can reveal the recorded count and error.</Empty>}
      </Panel>

      {forecast && <><Reasons forecast={forecast} /><RecentHistory forecast={forecast} /></>}
    </div>
  );
}

function ForecastRoute() {
  const info = useResource(api.dataset);
  return <DataView resource={info} label="Loading the replay period…">{data => <ForecastWorkspace bounds={data.replay} />}</DataView>;
}

export default function ForecastPage() {
  return <Suspense fallback={<Loading label="Loading forecast controls…" />}><ForecastRoute /></Suspense>;
}
