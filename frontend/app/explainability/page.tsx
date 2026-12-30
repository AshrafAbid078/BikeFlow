'use client';

import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { Suspense } from 'react';
import { ChartTable, comparisonColor, forecastColor, SeriesChart } from '@/components/charts';
import { Empty, Failure, Loading, Panel } from '@/components/ui';
import { api, type Evaluation, type Forecast } from '@/lib/api';
import { featureLabel, models, number, periodLabel, signed, timestampLabel } from '@/lib/format';
import { useResource } from '@/lib/use-resource';

const short = (label: string) => label.length > 13 ? `${label.slice(0, 12)}…` : label;

function GlobalImportance({ importance, version, archived }: { importance: Evaluation['global_importance']; version: string; archived: boolean }) {
  const rows = importance?.importance.map(item => ({ label: featureLabel(item.feature), tick: short(featureLabel(item.feature)), value: item.mean_abs_contribution })) ?? [];
  const series = [{ key: 'value', label: 'Mean absolute contribution', color: comparisonColor }];
  return (
    <Panel title="Global importance" description={importance && <>Refitted {models[importance.model]} · {version}</>}
      className="span-6 explain-global">
      {importance && rows.length ? <>
        <p className="subtext mb-3">Validation reference {periodLabel(importance.reference)}. Mean absolute contribution in rentals/hour.</p>
        <SeriesChart title="Global feature importance" rows={rows.slice(0, 8)} series={series} unit="rentals/hour" mode="horizontal" decimals tall />
        {rows.length > 8 && <p className="subtext">Chart shows the eight largest feature contributions.</p>}
        <ChartTable title="Global feature importance in rentals/hour" rows={rows} series={series} decimals />
      </> : <Empty title={archived ? 'Archived global importance unavailable' : 'Global importance unavailable'}>Global contributions are available for a version’s champion when its diagnostics are saved.</Empty>}
    </Panel>
  );
}

function LocalImportance({ forecast }: { forecast: Forecast }) {
  const rows = forecast.explanation.contributions.map(item => ({ label: featureLabel(item.feature), tick: short(featureLabel(item.feature)), value: item.value }));
  const series = [{ key: 'value', label: 'Signed contribution', color: forecastColor }];
  return (
    <Panel title="Local contributions" description={`${timestampLabel(forecast.target_timestamp)} · ${forecast.model_version}`} className="span-6 explain-local">
      {forecast.explanation.status === 'available' && rows.length ? <>
        <p className="subtext mb-3">Signed effects on the raw forecast, in rentals/hour.</p>
        <SeriesChart title="Signed local feature contributions" rows={rows.slice(0, 8)} series={series} unit="rentals/hour" mode="signed" decimals tall />
        {rows.length > 8 && <p className="subtext">Chart shows the eight largest effects by magnitude. The table includes every contribution.</p>}
        <ChartTable title="Signed local contributions in rentals/hour" rows={rows} series={series} decimals />
      </> : <Empty title="Local explanation unavailable">The saved forecast is available.</Empty>}
    </Panel>
  );
}

function Calculation({ forecast }: { forecast: Forecast }) {
  const detail = forecast.explanation;
  const available = detail.status === 'available';
  const adjustment = detail.numerical_adjustment;
  return (
    <Panel title="From base value to saved forecast" description="All values are in rentals/hour." className="span-12 explain-calculation">
      <dl className="fact-grid calculation-grid">
        {available && <><div><dt>Base value</dt><dd>{detail.base_value === null ? '—' : number(detail.base_value)}</dd></div>
          <div><dt>Sum of contributions</dt><dd>{signed(detail.contributions.reduce((sum, item) => sum + item.value, 0))}</dd></div>
          {adjustment !== null && adjustment !== 0 && <div><dt>Numerical adjustment</dt><dd>{adjustment > 0 ? '+' : ''}{adjustment.toFixed(6)}</dd></div>}</>}
        <div><dt>Raw prediction</dt><dd>{number(forecast.raw_prediction)}</dd></div>
        {forecast.clip_adjustment > 0 && <div><dt>Clipping adjustment</dt><dd>{signed(forecast.clip_adjustment)}</dd></div>}
        <div><dt>Saved forecast</dt><dd className="text-teal-800">{number(forecast.prediction)}</dd></div>
      </dl>
      <p className="subtext mt-4">Values are rounded for display. Contributions describe this fitted model and do not establish causation.</p>
    </Panel>
  );
}

function ExplainabilityWorkspace() {
  const selected = useSearchParams().get('forecast_id') || '';
  const forecasts = useResource(api.forecasts());
  const active = useResource(selected ? null : api.models);
  const saved = useResource(selected ? api.forecast(selected) : null);
  const activeVersion = active.status === 'ready' ? active.data.active_version : null;
  const version = selected ? saved.status === 'ready' ? saved.data.model_version : null : activeVersion;
  const diagnostics = useResource(version ? api.evaluation(version) : null);
  const items = forecasts.status === 'ready' ? forecasts.data.items : [];

  function choose(value: string) {
    const query = value ? `?forecast_id=${encodeURIComponent(value)}` : '';
    window.history.replaceState(null, '', `/explainability${query}`);
  }

  return (
    <div className="board">
      <Panel title="Choose a saved forecast" className="span-12"
        action={<Link href="/history" className="text-link">Browse history</Link>}>
        <label className="field explain-select"><span>Saved forecast</span><select value={selected} onChange={event => choose(event.target.value)}>
          <option value="">Active model · global importance</option>
          {selected && !items.some(item => item.forecast_id === selected) && <option value={selected}>
            {saved.status === 'ready' ? `${timestampLabel(saved.data.target_timestamp)} · ${saved.data.model_version}` : 'Requested forecast'}
          </option>}
          {items.map(item => <option key={item.forecast_id} value={item.forecast_id}>{timestampLabel(item.target_timestamp)} · {item.model_version}</option>)}
        </select></label>
        {forecasts.status === 'loading' && <p className="subtext" role="status">Loading saved forecast choices…</p>}
        {forecasts.status === 'error' && <div className="mt-3"><Failure title="Saved forecast choices unavailable" message={forecasts.error.message} retry={forecasts.retry} /></div>}
      </Panel>

      {selected && saved.status === 'ready' && <LocalImportance forecast={saved.data} />}
      {selected && saved.status === 'loading' && <Panel title="Local contributions" className="span-6 explain-local"><Loading label="Loading the saved forecast explanation…" chart /></Panel>}
      {selected && saved.status === 'error' && <Panel title="Local contributions" className="span-12 explain-local">
        {saved.error.code === 'NOT_FOUND' ? <Empty title="Saved forecast unavailable" action={<Link href="/history" className="button button-secondary">Return to History</Link>}>The requested forecast could not be found.</Empty>
          : <Failure title="Saved explanation unavailable" message={saved.error.message} retry={saved.retry} />}
      </Panel>}

      {diagnostics.status === 'ready' && <GlobalImportance importance={diagnostics.data.global_importance} version={diagnostics.data.version} archived={Boolean(selected)} />}
      {diagnostics.status === 'error' && <Panel title="Global importance" className="span-6 explain-global">
        {diagnostics.error.code === 'NOT_FOUND' ? <Empty title="Archived global importance unavailable">This saved version has no archived diagnostics. Its local contributions are shown separately.</Empty>
          : <Failure title="Global importance unavailable" message={diagnostics.error.message} retry={diagnostics.retry} />}
      </Panel>}
      {(diagnostics.status === 'loading' || (!selected && active.status === 'loading')) && <Panel title="Global importance" className="span-6 explain-global"><Loading label="Loading version-specific importance…" chart /></Panel>}
      {!selected && active.status === 'error' && <Panel title="Global importance" className="span-6 explain-global"><Failure message={active.error.message} retry={active.retry} /></Panel>}
      {!selected && <Panel title="Inspect a forecast" className="span-6 explain-local">
        <p className="subtext">Select a saved forecast to see how its recent observations and calendar features contributed.</p>
        <Link href="/forecast" className="button button-primary mt-3">Go to Forecast</Link>
        <p className="subtext mt-4">Global importance describes how the refitted model used its inputs. Attribution does not establish causation.</p>
      </Panel>}
      {selected && saved.status === 'ready' && <Calculation forecast={saved.data} />}
    </div>
  );
}

export default function ExplainabilityPage() {
  return <Suspense fallback={<Loading label="Loading explainability…" />}><ExplainabilityWorkspace /></Suspense>;
}
