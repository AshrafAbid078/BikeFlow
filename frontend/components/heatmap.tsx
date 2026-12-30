'use client';

import { type KeyboardEvent, useRef, useState } from 'react';
import type { Analytics } from '@/lib/api';
import { hourLabel, integer, number, periodLabel, weekdays } from '@/lib/format';
import { Empty, Panel } from './ui';

const palette = ['#e4f5f1', '#b3e5da', '#78c9ba', '#3b9f91', '#15796f', '#104d48'];

export function DemandHeatmap({ analytics }: { analytics: Analytics }) {
  const [current, setCurrent] = useState(0);
  const [inspected, setInspected] = useState<number | null>(null);
  const cells = useRef<(HTMLButtonElement | null)[]>([]);
  const maximum = Math.max(0, ...analytics.heatmap.map(cell => cell.mean_hourly_rentals ?? 0));

  function describe(index: number) {
    const cell = analytics.heatmap[index];
    const period = `${weekdays[cell.weekday]} at ${hourLabel(cell.hour)}`;
    return cell.mean_hourly_rentals === null ? `${period} · No observations`
      : `${period} · ${number(cell.mean_hourly_rentals)} rentals/hour · ${integer(cell.observed_hours)} observed hours`;
  }

  function move(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const col = index % 24;
    const offset = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -24, ArrowDown: 24, Home: -col, End: 23 - col }[event.key];
    if (event.key === 'Escape') setInspected(null);
    if (offset === undefined) return;
    event.preventDefault();
    const next = Math.min(Math.max(0, index + offset), analytics.heatmap.length - 1);
    cells.current[next]?.focus();
  }

  return (
    <Panel title="Demand by weekday and hour" description={`${periodLabel(analytics.period)} · mean rentals/hour`} className="span-12">
      <div className="heatmap-legend" role="group" aria-label="Heatmap legend">
        <span>Lower demand</span><span className="heatmap-scale" aria-hidden="true">{palette.map(color => <i key={color} style={{ background: color }} />)}</span>
        <span>Higher demand</span><span className="heatmap-empty" aria-hidden="true" /><span>No observations</span>
      </div>
      <p id="heatmap-instructions" className="subtext">Use arrow keys to explore the grid. Hours follow the dataset-local clock.</p>
      <div className="heatmap-detail" role="status">{inspected === null ? 'Select a cell for its mean and sample count.' : describe(inspected)}</div>
      {analytics.observed_hours ? (
        <div className="table-scroll heatmap-scroll" role="region" aria-label="Scrollable weekday demand heatmap">
          <table className="heatmap" aria-describedby="heatmap-instructions">
            <caption className="sr-only">Weekday by dataset-local hour demand</caption>
            <thead><tr><th scope="col">Day</th>{Array.from({ length: 24 }, (_, hour) => <th key={hour} scope="col">{hourLabel(hour)}</th>)}</tr></thead>
            <tbody>{weekdays.map((day, weekday) => (
              <tr key={day}><th scope="row">{day.slice(0, 3)}</th>
                {analytics.heatmap.slice(weekday * 24, weekday * 24 + 24).map((cell, hour) => {
                  const index = weekday * 24 + hour;
                  const level = Math.min(palette.length - 1, Math.floor((cell.mean_hourly_rentals ?? 0) / (maximum || 1) * palette.length));
                  return <td key={hour}><button type="button" tabIndex={current === index ? 0 : -1}
                    ref={element => { cells.current[index] = element; }} aria-label={describe(index)}
                    className={cell.mean_hourly_rentals === null ? 'heatmap-empty' : ''}
                    style={cell.mean_hourly_rentals === null ? undefined : { background: palette[level] }}
                    onFocus={() => { setCurrent(index); setInspected(index); }} onPointerEnter={() => setInspected(index)}
                    onClick={() => { setCurrent(index); setInspected(index); }} onKeyDown={event => move(event, index)} /></td>;
                })}
              </tr>
            ))}</tbody>
          </table>
        </div>
      ) : <Empty title="No hours match these filters">Clear a filter or choose a different period.</Empty>}
    </Panel>
  );
}
