'use client';

import { SplitTimeline } from '@/components/split-timeline';
import { DataView, Panel, SourceLink } from '@/components/ui';
import { api } from '@/lib/api';
import { integer, models, percentage, periodLabel } from '@/lib/format';
import { useResource } from '@/lib/use-resource';

export default function AboutPage() {
  const dataset = useResource(api.dataset);
  const comparison = useResource(api.models);

  return (
    <div className="board">
      <Panel title="Dataset and attribution" className="span-6 tablet-pair">
        <DataView resource={dataset} label="Loading dataset information…">{info => <div className="prose-stack">
          <p>{info.source} covers {periodLabel(info.period)}. The hourly file records system-wide rentals for Capital Bikeshare in Washington, D.C.</p>
          <p>Hadi Fanaee-T (2013), UCI Machine Learning Repository. Licensed under {info.license}.</p>
          <p><SourceLink href={info.source_url}>UCI dataset and codebook</SourceLink></p>
          <p><SourceLink href="https://doi.org/10.24432/C5W894">Dataset DOI</SourceLink></p>
        </div>}</DataView>
      </Panel>
      <Panel title="How the replay works" className="span-6 tablet-pair">
        <div className="prose-stack">
          <p>At the start of each December 2012 hour, BikeFlow estimates rentals during that hour using calendar facts and observations from completed hours. It assumes those observations were reported immediately.</p>
          <p>Each completed hour becomes available to later forecasts. The fitted model stays frozen throughout the replay.</p>
          <p>Hours follow the source’s dataset-local clock. Weather filters group recorded weather into UCI categories. Temperature, feels-like temperature, humidity and wind speed remain normalized in the source.</p>
        </div>
      </Panel>
      <Panel title="Evaluation and coverage" className="span-12">
        <DataView resource={comparison} label="Loading evaluation periods…">{data => <>
          <SplitTimeline data={data} />
          <p className="subtext mt-4">{models[data.champion]} was selected on validation MAE. The frozen December comparison used the same eligible hours for all six experiments.</p>
          <dl className="fact-grid mt-4">{data.coverage.map(split => <div key={split.split}>
            <dt>{split.split === 'test' ? 'December test' : 'Validation'}</dt>
            <dd>{integer(split.eligible_hours)} of {integer(split.grid_hours)} hours · {percentage(split.coverage)}
              <span className="subtext block font-normal">{integer(split.excluded_target)} missing targets and {integer(split.excluded_lag)} without the required lag history.</span>
            </dd>
          </div>)}</dl>
        </>}</DataView>
      </Panel>
      <Panel title="Missing hours and leakage controls" className="span-6 tablet-pair">
        <div className="prose-stack">
          {dataset.status === 'ready' && <p>{integer(dataset.data.missing_hours)} of {integer(dataset.data.grid_hours)} hours have no source observation. Charts keep these gaps visible.</p>}
          <p>To score or replay an hour, the source must contain the target and counts from one hour, one day and one week earlier. The forecast itself uses only earlier observations and known calendar facts. Target-hour weather and the separate casual and registered counts are excluded from model inputs.</p>
          <p>Training, validation and testing follow chronological splits. The December data served as the frozen final comparison.</p>
        </div>
      </Panel>
      <Panel title="Limitations and shared history" className="span-6 tablet-pair">
        <div className="prose-stack">
          <p>This demo covers one historical system and a single December test period. Its results describe eligible hours in that period. The model cannot report current demand or station-level conditions.</p>
          <p>Saved forecasts are shared with other visitors. Revealing an actual records the choice only in this tab until reload. Historical statistics and evaluation charts can include actual counts.</p>
          <p><SourceLink href="https://github.com/AshrafAbid078/BikeFlow">Project source and verification</SourceLink></p>
        </div>
      </Panel>
    </div>
  );
}
