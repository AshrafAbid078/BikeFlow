import type { DateRange, Model } from './api';

export const models: Record<Model, string> = {
  persistence: 'Previous hour', daily_naive: 'Previous day', weekly_naive: 'Previous week',
  ridge: 'Ridge', random_forest: 'Random Forest', xgboost: 'XGBoost',
};

export const seasons = { 1: 'Winter', 2: 'Spring', 3: 'Summer', 4: 'Fall' } as const;
export const weatherNames = { 1: 'Clear or partly cloudy', 2: 'Mist or cloudy', 3: 'Light rain or snow', 4: 'Severe rain, snow or fog' } as const;
export const weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const whole = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const compact = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1, notation: 'compact' });
const percent = new Intl.NumberFormat('en-US', { style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 2 });

export const integer = (value: number) => whole.format(value);
export const number = (value: number) => decimal.format(value);
export const axisNumber = (value: number) => compact.format(value);
export const percentage = (value: number) => percent.format(value);
export const signed = (value: number) => value > 0 ? `+${number(value)}` : number(value);
export const hourLabel = (value: number) => `${String(value).padStart(2, '0')}:00`;
export const clockLabel = (stamp: string) => stamp.slice(11, 16);
export const utcLabel = (stamp: string) => `${stamp.slice(0, 10)} ${stamp.slice(11, 19)} UTC`;

export function dateLabel(date: string, year = true) {
  const month = months[Number(date.slice(5, 7)) - 1];
  return `${month} ${Number(date.slice(8, 10))}${year ? `, ${date.slice(0, 4)}` : ''}`;
}

export const timestampLabel = (stamp: string) => `${dateLabel(stamp)} · ${clockLabel(stamp)}`;
export const periodLabel = (period: DateRange) => `${dateLabel(period.start)} – ${dateLabel(period.end)}`;

export function dateIssue(from: string, to: string, bounds: DateRange) {
  if (!from || !to) return 'Enter both dates.';
  if (from < bounds.start || from > bounds.end || to < bounds.start || to > bounds.end) return `Choose dates within ${periodLabel(bounds)}.`;
  if (from > to) return 'The end date must be on or after the start date.';
  return '';
}

const featureNames: Record<string, string> = {
  hour: 'Hour of day', weekday: 'Day of week', month: 'Month', season: 'Season', holiday: 'Holiday',
  working_day: 'Working day', weekend: 'Weekend', hour_sin: 'Hour sine', hour_cos: 'Hour cosine',
  weekday_sin: 'Weekday sine', weekday_cos: 'Weekday cosine', temp_lag_1: 'Previous temperature',
  atemp_lag_1: 'Previous feels-like temperature', hum_lag_1: 'Previous humidity',
  windspeed_lag_1: 'Previous wind speed', weathersit_lag_1: 'Previous weather category',
};

export function featureLabel(feature: string) {
  if (feature.startsWith('lag_')) {
    const hours = Number(feature.slice(4));
    return `Rentals ${hours} ${hours === 1 ? 'hour' : 'hours'} earlier`;
  }
  const rolling = /^rolling_(mean|std|min|max)_(\d+)$/.exec(feature);
  if (rolling) {
    const statistic = { mean: 'mean', std: 'standard deviation', min: 'minimum', max: 'maximum' } as const;
    return `${rolling[2]}-hour ${statistic[rolling[1] as keyof typeof statistic]}`;
  }
  return featureNames[feature] ?? feature.replaceAll('_', ' ');
}
