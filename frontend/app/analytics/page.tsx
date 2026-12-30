'use client';

import { type FormEvent, useState } from 'react';
import { Filter, RotateCcw } from 'lucide-react';
import { DemandHeatmap } from '@/components/heatmap';
import { CategoryMeans, DailyDemand } from '@/components/observations';
import { DataView, DateFields, FormError, Panel } from '@/components/ui';
import { api, type Category, type DateRange, type Filters } from '@/lib/api';
import { dateIssue, integer, periodLabel, seasons, weatherNames } from '@/lib/format';
import { useResource } from '@/lib/use-resource';

function AnalyticsWorkspace({ bounds }: { bounds: DateRange }) {
  const [draft, setDraft] = useState(bounds);
  const [season, setSeason] = useState('');
  const [weather, setWeather] = useState('');
  const [filters, setFilters] = useState<Filters>({});
  const [issue, setIssue] = useState('');
  const analytics = useResource(api.analytics(filters));

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const problem = dateIssue(draft.start, draft.end, bounds);
    setIssue(problem);
    if (problem) return;
    setFilters({ ...draft, season: season ? Number(season) as Category : undefined, weather: weather ? Number(weather) as Category : undefined });
  }

  function reset() {
    setDraft(bounds);
    setSeason('');
    setWeather('');
    setIssue('');
    setFilters({});
  }

  return (
    <div className="board">
      <Panel title="Filter observations" className="span-12"
        description={`Available period ${periodLabel(bounds)}. All charts use the same applied filters.`}>
        <form className="filter-form" onSubmit={apply} noValidate>
          <DateFields bounds={bounds} range={draft} onChange={setDraft} errorId={issue ? 'analytics-date-error' : undefined} />
          <label className="field"><span>Season</span><select value={season} onChange={event => setSeason(event.target.value)}>
            <option value="">All seasons</option>{Object.entries(seasons).map(([id, label]) => <option value={id} key={id}>{label}</option>)}
          </select></label>
          <label className="field"><span>Recorded weather</span><select value={weather} onChange={event => setWeather(event.target.value)}>
            <option value="">All weather</option>{Object.entries(weatherNames).map(([id, label]) => <option value={id} key={id}>{label}</option>)}
          </select></label>
          <div className="filter-actions">
            <button type="submit" className="button button-primary"><Filter size={16} aria-hidden="true" /> Apply filters</button>
            <button type="button" className="button button-secondary" onClick={reset}><RotateCcw size={15} aria-hidden="true" /> Reset</button>
          </div>
          <FormError id="analytics-date-error" message={issue} />
        </form>
      </Panel>
      {analytics.status === 'ready' ? <>
        <div className="span-12 filter-status" role="status"><strong>{integer(analytics.data.observed_hours)} observed hours</strong>
          <span>{periodLabel(analytics.data.period)}</span>
          {analytics.data.season && <span>{seasons[analytics.data.season]}</span>}
          {analytics.data.weather && <span>{weatherNames[analytics.data.weather]}</span>}
        </div>
        <DailyDemand analytics={analytics.data} />
        <DemandHeatmap analytics={analytics.data} />
        <CategoryMeans analytics={analytics.data} kind="season" /><CategoryMeans analytics={analytics.data} kind="weather" />
      </> : <Panel title="Demand charts" className="span-12"><DataView resource={analytics} chart label="Loading filtered observations…">{() => null}</DataView></Panel>}
    </div>
  );
}

export default function AnalyticsPage() {
  const info = useResource(api.dataset);
  return <DataView resource={info} label="Loading the available date range…">{data => <AnalyticsWorkspace bounds={data.period} />}</DataView>;
}
