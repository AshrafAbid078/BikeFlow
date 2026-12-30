'use client';

import { type Analytics, type Category } from '@/lib/api';
import { dateLabel, hourLabel, periodLabel, seasons, weatherNames } from '@/lib/format';
import { ChartTable, type ChartRow, observedColor, SeriesChart } from './charts';
import { Empty, Panel } from './ui';

const totalSeries = [{ key: 'total', label: 'Observed rentals', color: observedColor }];
const meanSeries = [{ key: 'mean', label: 'Mean rentals/hour', color: '#0f766e' }];

export function DailyDemand({ analytics, compact = false }: { analytics: Analytics; compact?: boolean }) {
  const title = 'Daily rental totals';
  const rows = analytics.daily.map(day => ({ label: dateLabel(day.date), tick: dateLabel(day.date, false), samples: day.observed_hours, total: day.total_rentals }));
  return (
    <Panel title={title} description={`${periodLabel(analytics.period)} · rentals/day`} className={compact ? 'span-8' : 'span-12'}>
      {analytics.observed_hours ? <>
        <SeriesChart title={title} rows={rows} series={totalSeries} unit="rentals/day" />
        <p className="subtext">Daily totals use the hours recorded that day. Gaps indicate days without matching observations.</p>
        <ChartTable title={title} rows={rows} series={totalSeries} />
      </> : <Empty title="No daily observations">Choose a wider date range or clear a filter.</Empty>}
    </Panel>
  );
}

export function HourlyProfile({ analytics }: { analytics: Analytics }) {
  const title = 'Hourly demand profile';
  const rows = analytics.hourly.map(hour => ({ label: hourLabel(hour.hour), samples: hour.observed_hours, mean: hour.mean_hourly_rentals }));
  return (
    <Panel title={title} description={`${periodLabel(analytics.period)} · rentals/hour`} className="span-4">
      {analytics.observed_hours ? <>
        <SeriesChart title={title} rows={rows} series={meanSeries} unit="rentals/hour" mode="bar" decimals />
        <p className="subtext">Mean demand by dataset-local hour of day.</p>
        <ChartTable title={title} rows={rows} series={meanSeries} decimals />
      </> : <Empty title="No hourly observations" />}
    </Panel>
  );
}

export function CategoryMeans({ analytics, kind }: { analytics: Analytics; kind: 'season' | 'weather' }) {
  const title = kind === 'season' ? 'Demand by season' : 'Demand by weather';
  const groups = kind === 'season'
    ? analytics.by_season.map(row => ({ ...row, category: row.season }))
    : analytics.by_weather.map(row => ({ ...row, category: row.weather }));
  const names = kind === 'season' ? seasons : weatherNames;
  const weatherTicks: Record<Category, string> = { 1: 'Clear', 2: 'Mist', 3: 'Light', 4: 'Severe' };
  const rows: ChartRow[] = groups.map(row => ({ label: names[row.category], tick: kind === 'season' ? undefined : weatherTicks[row.category], samples: row.observed_hours, mean: row.mean_hourly_rentals }));
  return (
    <Panel title={title} description={`${periodLabel(analytics.period)} · rentals/hour`} className="span-6 tablet-pair">
      {analytics.observed_hours ? <>
        <SeriesChart title={title} rows={rows} series={meanSeries} unit="rentals/hour" mode="bar" decimals />
        <ChartTable title={title} rows={rows} series={meanSeries} decimals />
      </> : <Empty title={`No observations by ${kind}`} />}
    </Panel>
  );
}
