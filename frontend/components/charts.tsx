'use client';

import { useState } from 'react';
import {
  Bar, BarChart, CartesianGrid, Cell, type DotItemDotProps, Line, LineChart, ReferenceLine,
  ResponsiveContainer, Tooltip, type TooltipContentProps, XAxis, YAxis,
} from 'recharts';
import { axisNumber, integer, number } from '@/lib/format';

export const observedColor = '#334155';
export const forecastColor = '#0f766e';
export const comparisonColor = '#4338ca';
export const errorColor = '#a04a08';

export type ChartRow = { label: string; tick?: string; samples?: number; position?: number; [key: string]: string | number | null | undefined };
export type Series = { key: string; label: string; color: string; dash?: string; marker?: 'circle' | 'diamond'; whole?: boolean };

type ChartProps = {
  title: string;
  rows: ChartRow[];
  series: Series[];
  unit: string;
  mode?: 'line' | 'bar' | 'signed' | 'horizontal' | 'histogram';
  decimals?: boolean;
  tall?: boolean;
};

function ChartTip({ active, payload, unit, decimals, series }: TooltipContentProps & { unit: string; decimals: boolean; series: Series[] }) {
  if (!active || !payload.length) return null;
  const row = payload[0].payload as ChartRow;
  return (
    <div className="chart-tooltip" role="status">
      <strong>{row.label}</strong>
      {payload.map(item => (
        <div key={String(item.dataKey)}>{item.name}: {typeof item.value === 'number' ? (decimals && !series.find(line => line.key === item.dataKey)?.whole ? number(item.value) : integer(item.value)) : 'No observations'} {typeof item.value === 'number' && unit}</div>
      ))}
      {row.samples !== undefined && <div>{integer(row.samples)} observed {row.samples === 1 ? 'hour' : 'hours'}</div>}
    </div>
  );
}

function marker(item: Series) {
  if (!item.marker) return false;
  return function ChartMarker({ cx, cy, index }: DotItemDotProps) {
    if (cx === undefined || cy === undefined) return null;
    const key = `${item.key}-${index}`;
    return item.marker === 'diamond'
      ? <polygon key={key} points={`${cx},${cy - 5} ${cx + 5},${cy} ${cx},${cy + 5} ${cx - 5},${cy}`} fill={item.color} />
      : <circle key={key} cx={cx} cy={cy} r={item.key === 'actual' ? 4 : 2.3} fill={item.color} />;
  };
}

export function SeriesChart({ title, rows, series, unit, mode = 'line', decimals = false, tall = false }: ChartProps) {
  const [dismissed, setDismissed] = useState(false);
  const name = series[0].key;
  const maxMagnitude = Math.max(1, ...rows.map(row => Math.abs(Number(row[name]))));
  const ticks = { fill: '#475569', fontSize: 11 };
  const margin = { top: 9, right: 12, bottom: 6, left: 0 };
  const tickLabels = new Map(rows.map(row => [row.label, row.tick ?? row.label]));
  const tip = <Tooltip active={dismissed ? false : undefined} isAnimationActive={false} filterNull={false}
    content={props => <ChartTip {...props} unit={unit} decimals={decimals} series={series} />} />;
  const bars = series.map(item => (
    <Bar key={item.key} dataKey={item.key} name={item.label} fill={item.color} isAnimationActive={false}
      radius={mode === 'signed' || mode === 'horizontal' ? [0,3,3,0] : [3,3,0,0]} maxBarSize={40}>
      {mode === 'signed' && rows.map(row => <Cell key={row.label} fill={Number(row[item.key]) < 0 ? errorColor : item.color} />)}
    </Bar>
  ));

  return (
    <div>
      {series.length > 1 && <ul className="chart-legend" aria-label="Chart series">{series.map(item => (
        <li key={item.key}><span aria-hidden="true" className={item.marker === 'diamond' || item.key === 'actual' && mode === 'line' && series.some(line => line.marker === 'diamond') ? 'legend-mark' : 'legend-line'}
          style={item.marker === 'diamond' ? { background: item.color, width: 8, height: 8, transform: 'rotate(45deg)' }
            : item.key === 'actual' && series.some(line => line.marker === 'diamond') ? { background: item.color, width: 8, height: 8, borderRadius: '50%' }
            : { borderColor: item.color, borderTopStyle: item.dash ? 'dashed' : 'solid' }} />{item.label}</li>
      ))}</ul>}
      <div className={`chart-area ${tall ? 'chart-tall' : ''}`} role="group" aria-label={`${title}. Use arrow keys to inspect points.`}
        onPointerMoveCapture={() => { if (dismissed) setDismissed(false); }}
        onPointerDownCapture={() => setDismissed(false)}
        onFocusCapture={() => setDismissed(false)}
        onKeyDownCapture={event => {
          if (event.key === 'Escape') setDismissed(true);
          if (event.key.startsWith('Arrow')) setDismissed(false);
        }}>
        <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={{ width: 320, height: 220 }}>
          {mode === 'signed' || mode === 'horizontal' ? (
            <BarChart data={rows} layout="vertical" margin={margin} accessibilityLayer>
              <CartesianGrid horizontal={false} stroke="#e2e8f0" />
              <XAxis type="number" domain={mode === 'signed' ? [-maxMagnitude, maxMagnitude] : [0, 'auto']} tick={ticks} tickFormatter={axisNumber} />
              <YAxis type="category" dataKey="label" tickFormatter={label => tickLabels.get(label) ?? label} width={88} tick={ticks} interval={0} tickLine={false} />
              <ReferenceLine x={0} stroke={observedColor} />{tip}{bars}
            </BarChart>
          ) : mode === 'histogram' ? (
            <BarChart data={rows} margin={margin} accessibilityLayer>
              <CartesianGrid vertical={false} stroke="#e2e8f0" />
              <XAxis type="number" dataKey="position" domain={[(min: number) => Math.min(0, min), (max: number) => Math.max(0, max)]} tick={ticks} tickFormatter={axisNumber} />
              <YAxis tick={ticks} tickFormatter={axisNumber} width={39} allowDecimals={false} />
              <ReferenceLine x={0} stroke={observedColor} strokeDasharray="3 3" />{tip}{bars}
            </BarChart>
          ) : mode === 'bar' ? (
            <BarChart data={rows} margin={margin} accessibilityLayer>
              <CartesianGrid vertical={false} stroke="#e2e8f0" />
              <XAxis dataKey="label" tick={ticks} tickFormatter={label => tickLabels.get(label) ?? label} minTickGap={18} tickLine={false} />
              <YAxis tick={ticks} tickFormatter={axisNumber} width={39} />{tip}{bars}
            </BarChart>
          ) : (
            <LineChart data={rows} margin={margin} accessibilityLayer>
              <CartesianGrid vertical={false} stroke="#e2e8f0" />
              <XAxis dataKey="label" tick={ticks} tickFormatter={label => tickLabels.get(label) ?? label} minTickGap={24} tickLine={false} />
              <YAxis tick={ticks} tickFormatter={axisNumber} width={39} />{tip}
              {series.map(item => <Line key={item.key} dataKey={item.key} name={item.label} type="linear" stroke={item.color}
                strokeWidth={2} strokeDasharray={item.dash} isAnimationActive={false} connectNulls={false} dot={marker(item)} />)}
            </LineChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export function ChartTable({ title, rows, series, decimals = false, sampleLabel = 'Observed hours' }: {
  title: string; rows: ChartRow[]; series: Series[]; decimals?: boolean; sampleLabel?: string;
}) {
  const [open, setOpen] = useState(false);
  const samples = rows.some(row => row.samples !== undefined);
  return (
    <details className="data-details" onToggle={event => setOpen(event.currentTarget.open)}>
      <summary>View data table<span className="sr-only"> for {title}</span></summary>
      {open && (
        <div className="table-scroll" tabIndex={0} role="region" aria-label={`${title} data table`}>
          <table className="data-table">
            <caption className="sr-only">{title}</caption>
            <thead><tr><th scope="col">Interval</th>{series.map(item => <th key={item.key} scope="col" className="numeric">{item.label}</th>)}
              {samples && <th scope="col" className="numeric">{sampleLabel}</th>}</tr></thead>
            <tbody>{rows.map(row => <tr key={row.label}><th scope="row">{row.label}</th>
              {series.map(({ key, whole }) => <td key={key} className="numeric">
                {typeof row[key] === 'number' ? (decimals && !whole ? number(row[key]) : integer(row[key])) : '—'}
              </td>)}{samples && <td className="numeric">{row.samples === undefined ? '—' : integer(row.samples)}</td>}
            </tr>)}</tbody>
          </table>
        </div>
      )}
    </details>
  );
}
