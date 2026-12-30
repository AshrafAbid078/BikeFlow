import { type Models } from '@/lib/api';
import { periodLabel } from '@/lib/format';

const sections = [
  { key: 'train', title: 'Train', description: 'Training and tuning' },
  { key: 'validation', title: 'Validation', description: 'Champion selection' },
  { key: 'test', title: 'December test', description: 'Frozen comparison' },
] as const;

export function SplitTimeline({ data }: { data: Models }) {
  return <ol className="split-timeline" aria-label="Chronological evaluation splits">{sections.map(item => (
    <li key={item.key} className={`split-${item.key}`}>
      <strong>{item.title}</strong><p>{periodLabel(data[item.key])}</p><span>{item.description}</span>
    </li>
  ))}</ol>;
}
