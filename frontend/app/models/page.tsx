'use client';

import { useState } from 'react';
import { ChartTable, type ChartRow, errorColor, forecastColor, observedColor, SeriesChart } from '@/components/charts';
import { SplitTimeline } from '@/components/split-timeline';
import { DataView, Empty, Panel } from '@/components/ui';
import { api, type Benchmark, type Evaluation, type Model, type Models, type Split } from '@/lib/api';
import { dateLabel, hourLabel, integer, models, number, percentage, periodLabel, timestampLabel } from '@/lib/format';
import { useResource } from '@/lib/use-resource';

const metrics = [
  { key: 'mae', title: 'MAE', format: number }, { key: 'rmse', title: 'RMSE', format: number },
  { key: 'r2', title: 'R²', format: number }, { key: 'wape', title: 'WAPE', format: percentage },
  { key: 'improvement_vs_weekly', title: 'vs. previous week', format: percentage },
  { key: 'peak_mae', title: 'Peak MAE', format: number },
] as const;

function Benchmarks({ rows, selected, champion, choose }: { rows: Benchmark[]; selected: Model; champion: Model; choose: (model: Model) => void }) {
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Scrollable benchmark table">
      <table className="data-table benchmark-table">
        <caption className="sr-only">Benchmark scores. MAE, RMSE and peak MAE are rentals per hour.</caption>
        <thead><tr><th scope="col" className="pinned">Experiment</th>{metrics.map(metric => <th key={metric.key} scope="col" className="numeric">{metric.title}</th>)}</tr></thead>
        <tbody>{rows.map(row => <tr key={row.model} className={selected === row.model ? 'selected-model' : ''}>
          <th scope="row" className="pinned">
            <button type="button" className="model-row-button" aria-pressed={selected === row.model} onClick={() => choose(row.model)}>{models[row.model]}</button>
            {row.model === champion && <span className="soft-badge">Validation champion</span>}
          </th>
          {metrics.map(metric => {
            const value = row[metric.key];
            return <td key={metric.key} className="numeric">{value === null ? <>
              — <span className="metric-reason">{row.undefined_reasons[metric.key] ?? 'Undefined for this split'}</span>
            </> : metric.format(value)}</td>;
          })}
        </tr>)}</tbody>
      </table>
    </div>
  );
}

function histogram(points: Evaluation['points']): ChartRow[] {
  if (!points.length) return [];
  const values = points.map(point => point.residual);
  const low = Math.min(0, ...values);
  const high = Math.max(0, ...values);
  const width = Math.max(1, Math.ceil((high - low) / 22));
  const offset = Math.floor(low / width) * width;
  const size = Math.floor((high - offset) / width) + 1;
  const bins = Array.from({ length: size }, (_, index) => {
    const start = offset + index * width;
    return { label: `${start} to <${start + width}`, position: start + width / 2, hours: 0 };
  });
  for (const value of values) bins[Math.floor((value - offset) / width)].hours += 1;
  return bins;
}

function Diagnostics({ evaluation, data }: { evaluation: Evaluation; data: Models }) {
  const range = data[evaluation.split];
  const interval = `${periodLabel(range)} · ${models[evaluation.model]}`;
  const saved = new Map(evaluation.points.map(point => [point.target_timestamp, point]));
  // UTC is used only for calendar arithmetic. The resulting clock strings remain dataset-local.
  const first = Date.parse(`${range.start}T00:00:00Z`);
  const last = Date.parse(`${range.end}T23:00:00Z`);
  const points: ChartRow[] = [];
  for (let hour = first; hour <= last; hour += 3_600_000) {
    const stamp = new Date(hour).toISOString().slice(0, 19);
    const point = saved.get(stamp);
    points.push({ label: timestampLabel(stamp), tick: dateLabel(stamp, false), actual: point?.actual ?? null, prediction: point?.prediction ?? null });
  }
  const actualSeries = [{ key: 'actual', label: 'Actual', color: observedColor, whole: true }, { key: 'prediction', label: 'Forecast', color: forecastColor, dash: '5 4' }];
  const residuals = histogram(evaluation.points);
  const residualSeries = [{ key: 'hours', label: 'Scored hours', color: errorColor }];
  const hourly = evaluation.segments.filter(segment => segment.group === 'hour').map(segment => ({
    label: hourLabel(Number(segment.bin)), samples: segment.count, mae: segment.mae,
  }));
  const hourlySeries = [{ key: 'mae', label: 'MAE', color: forecastColor }];

  return (
    <>
      <Panel title="Actual vs forecast" description={`${interval} · rentals/hour`} className="span-8">
        {evaluation.points.length ? <><SeriesChart title="Actual vs forecast" rows={points} series={actualSeries} unit="rentals/hour" decimals />
          <ChartTable title="Actual and forecast rentals/hour" rows={points} series={actualSeries} decimals /></> : <Empty title="No evaluation points" />}
      </Panel>
      <Panel title="Residual distribution" description={`${interval} · actual minus forecast (rentals/hour)`} className="span-4">
        {residuals.length ? <><SeriesChart title="Residual distribution" rows={residuals} series={residualSeries} unit="scored hours" mode="histogram" />
          <ChartTable title="Residual bins in rentals/hour" rows={residuals} series={residualSeries} /></> : <Empty title="No residuals for this split" />}
      </Panel>
      <Panel title="MAE by hour" description={`${interval} · rentals/hour`} className="span-12">
        {hourly.length ? <><SeriesChart title="MAE by local hour" rows={hourly} series={hourlySeries} unit="rentals/hour" mode="bar" decimals />
          <ChartTable title="Hourly MAE in rentals/hour" rows={hourly} series={hourlySeries} sampleLabel="Scored hours" decimals /></> : <Empty title="No hourly errors" />}
      </Panel>
    </>
  );
}

function ModelsWorkspace({ data }: { data: Models }) {
  const [split, setSplit] = useState<Split>('validation');
  const [selection, setSelection] = useState<Model>();
  const model = selection ?? data.champion;
  const evaluations = useResource(api.evaluation(data.active_version, split, model));
  const coverage = data.coverage.find(row => row.split === split);
  const rows = data.benchmarks.filter(row => row.split === split);

  return (
    <div className="board">
      <Panel title="Evaluation timeline" className="span-12"><SplitTimeline data={data} /></Panel>
      <Panel title="Experiment comparison" description="MAE, RMSE and peak MAE are in rentals/hour. WAPE and improvement are percentages."
        action={<span className="soft-badge">{models[data.champion]} · validation champion</span>} className="span-12 model-comparison">
        <div className="model-controls">
          <div className="segmented" role="group" aria-label="Evaluation split">
            <button type="button" aria-pressed={split === 'validation'} onClick={() => setSplit('validation')}>Validation</button>
            <button type="button" aria-pressed={split === 'test'} onClick={() => setSplit('test')}>December test</button>
          </div>
          <label className="field"><span>Diagnostic model</span><select value={model} onChange={event => setSelection(event.target.value as Model)}>
            {rows.map(row => <option key={row.model} value={row.model}>{models[row.model]}</option>)}
          </select></label>
          {coverage && <div className="coverage" role="status"><strong>{integer(coverage.eligible_hours)} / {integer(coverage.grid_hours)} eligible hours · {percentage(coverage.coverage)}</strong>
            <span>{integer(coverage.excluded_target)} missing targets · {integer(coverage.excluded_lag)} missing required lag history</span></div>}
        </div>
        {rows.length ? <Benchmarks rows={rows} selected={model} champion={data.champion} choose={setSelection} /> : <Empty title="No benchmarks for this split" />}
      </Panel>
      {evaluations.status === 'ready' ? <Diagnostics evaluation={evaluations.data} data={data} />
        : <Panel title="Evaluation diagnostics" className="span-12"><DataView resource={evaluations} label="Loading split-specific diagnostics…" chart>{() => null}</DataView></Panel>}
    </div>
  );
}

export default function ModelsPage() {
  const comparison = useResource(api.models);
  return <DataView resource={comparison} label="Loading the saved comparisons…">{data => <ModelsWorkspace data={data} />}</DataView>;
}
