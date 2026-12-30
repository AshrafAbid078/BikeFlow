'use client';

import Link from 'next/link';
import { ArrowRight, Bike, Clock3, Gauge, TrendingUp } from 'lucide-react';
import { DailyDemand, HourlyProfile } from '@/components/observations';
import { DataView, Empty, Panel, SourceLink } from '@/components/ui';
import { api } from '@/lib/api';
import { hourLabel, integer, models, number, periodLabel } from '@/lib/format';
import { useResource } from '@/lib/use-resource';

export default function Overview() {
  const dataset = useResource(api.dataset);
  const analytics = useResource(api.analytics());
  const comparisons = useResource(api.models);

  return (
    <div className="board">
      <Panel title="Capital Bikeshare demand" className="span-12 source-intro"
        action={<Link className="button button-primary" href="/forecast">Run a forecast <ArrowRight aria-hidden="true" size={17} /></Link>}>
        <DataView resource={dataset} label="Loading the dataset period…">{info => <div className="intro-details">
          <p className="font-semibold text-slate-700">{periodLabel(info.period)}</p>
          <div className="intro-meta"><SourceLink href={info.source_url}>{info.source}</SourceLink>
            <span>{integer(info.observed_hours)} of {integer(info.grid_hours)} hours observed</span><span>{integer(info.missing_hours)} missing</span></div>
        </div>}</DataView>
      </Panel>

      <DataView resource={dataset} label="Loading dataset statistics…">{info => <>
        <section className="panel span-3"><h2 className="stat-label"><Bike size={19} aria-hidden="true" />Total rentals</h2>
          <p className="stat-value" data-value={info.total_rentals}>{integer(info.total_rentals)}</p><p className="stat-detail">Recorded rentals</p></section>
        <section className="panel span-3"><h2 className="stat-label"><Gauge size={19} aria-hidden="true" />Mean demand</h2>
          <p className="stat-value" data-value={info.mean_hourly_rentals}>{number(info.mean_hourly_rentals)}</p><p className="stat-detail">Rentals per observed hour</p></section>
        <section className="panel span-3"><h2 className="stat-label"><Clock3 size={19} aria-hidden="true" />Peak hour</h2>
          <p className="stat-value">{hourLabel(info.peak_hour)}</p><p className="stat-detail">Highest mean demand by local hour</p></section>
      </>}</DataView>
      <section className="panel span-3"><h2 className="stat-label"><TrendingUp size={19} aria-hidden="true" />December test MAE</h2>
        <DataView resource={comparisons} label="Loading the test score…">{data => {
          const score = data.benchmarks.find(row => row.split === 'test' && row.model === data.champion);
          return score ? <><p className="stat-value" data-value={score.mae}>{number(score.mae)}</p>
            <p className="stat-detail"><Link className="text-link" href="/models">{models[data.champion]}</Link> · rentals/hour</p></> : <Empty title="Test score unavailable" />;
        }}</DataView>
      </section>

      {analytics.status === 'ready' ? <>
        <DailyDemand analytics={analytics.data} compact /><HourlyProfile analytics={analytics.data} />
      </> : <Panel title="Observed demand" className="span-12"><DataView resource={analytics} label="Loading historical charts…" chart>{() => null}</DataView></Panel>}
    </div>
  );
}
