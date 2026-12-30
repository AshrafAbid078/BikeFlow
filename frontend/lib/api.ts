export type DateRange = { start: string; end: string };
export type Hour = string;
export type Version = string;
export type Model = 'persistence' | 'daily_naive' | 'weekly_naive' | 'ridge' | 'random_forest' | 'xgboost';
export type Split = 'validation' | 'test';
export type Category = 1 | 2 | 3 | 4;
export type Method = 'shap' | 'ridge' | 'lag';
export type Page<T> = { items: T[]; page: number; page_size: number; total: number };

export type DatasetInfo = {
  source: string;
  source_url: string;
  license: string;
  historical_mode: true;
  period: DateRange;
  replay: DateRange;
  observed_hours: number;
  grid_hours: number;
  missing_hours: number;
  total_rentals: number;
  mean_hourly_rentals: number;
  peak_hour: number;
  units: 'rentals/hour';
};

export type Summary = {
  forecast_id: string;
  target_timestamp: Hour;
  issued_at: Hour;
  created_at: string;
  prediction: number;
  units: 'rentals/hour';
  model_version: Version;
  historical_mode: true;
};

export type Contribution = { feature: string; value: number };
type Explanation = {
  status: 'available' | 'unavailable';
  method: Method;
  base_value: number | null;
  numerical_adjustment: number | null;
  contributions: Contribution[];
};

export type Forecast = Summary & {
  raw_prediction: number;
  clip_adjustment: number;
  explanation: Explanation;
  recent_history: { timestamp: Hour; count: number | null }[];
};

export type Actual = {
  forecast_id: string;
  target_timestamp: Hour;
  actual: number;
  absolute_error: number;
  units: 'rentals/hour';
};

type Aggregate = { observed_hours: number; total_rentals: number | null; mean_hourly_rentals: number | null };
export type Analytics = {
  period: DateRange;
  season: Category | null;
  weather: Category | null;
  observed_hours: number;
  daily: (Aggregate & { date: string })[];
  hourly: (Aggregate & { hour: number })[];
  heatmap: (Aggregate & { weekday: number; hour: number })[];
  by_season: (Aggregate & { season: Category })[];
  by_weather: (Aggregate & { weather: Category })[];
};

export type Coverage = {
  split: Split;
  grid_hours: number;
  observed_hours: number;
  eligible_hours: number;
  excluded_target: number;
  excluded_lag: number;
  coverage: number;
};

export type Benchmark = {
  split: Split;
  model: Model;
  mae: number;
  rmse: number;
  r2: number | null;
  wape: number | null;
  improvement_vs_weekly: number | null;
  peak_mae: number | null;
  undefined_reasons: Record<string, string>;
};

export type Models = {
  active_version: Version;
  versions: Version[];
  champion: Model;
  train: DateRange;
  validation: DateRange;
  test: DateRange;
  peak_cutoff: number;
  coverage: Coverage[];
  benchmarks: Benchmark[];
};

export type Evaluation = {
  version: Version;
  split: Split;
  model: Model;
  points: { target_timestamp: Hour; actual: number; prediction: number; residual: number }[];
  segments: { group: 'hour' | 'day_type' | 'weather' | 'demand_band'; bin: string; count: number; mae: number | null }[];
  global_importance: {
    model: Model;
    reference: DateRange;
    method: Method;
    importance: { feature: string; mean_abs_contribution: number }[];
  } | null;
};

export type Filters = Partial<DateRange> & { season?: Category; weather?: Category };
type HistoryFilters = Partial<DateRange> & { model_version?: Version; page?: number };
type Query = Record<string, string | number | undefined>;
export type Endpoint<T> = string & { readonly responseType: T };

function endpoint<T>(path: string, params: Query = {}): Endpoint<T> {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined) query.set(key, String(value));
  }
  return (`/api/v1${path}${query.size ? `?${query}` : ''}`) as Endpoint<T>;
}

export const api = {
  dataset: endpoint<DatasetInfo>('/dataset/info'),
  models: endpoint<Models>('/models'),
  analytics: (filters: Filters = {}) => endpoint<Analytics>('/analytics', filters),
  eligible: (date: string) => endpoint<Page<Hour>>('/forecast/eligible', { date, page_size: 24 }),
  forecasts: (filters: HistoryFilters = {}) => endpoint<Page<Summary>>('/forecasts', { ...filters, page_size: 25 }),
  forecast: (id: string) => endpoint<Forecast>(`/forecasts/${encodeURIComponent(id)}`),
  actual: (id: string) => endpoint<Actual>(`/forecasts/${encodeURIComponent(id)}/actual`),
  evaluation: (version: Version, split?: Split, model?: Model) =>
    endpoint<Evaluation>(`/models/${encodeURIComponent(version)}/evaluation`, { split, model }),
};

const messages: Record<string, string> = {
  INVALID_TIMESTAMP: 'Choose a dataset-local hour from the list.',
  INVALID_REQUEST: 'Check your selections and try again.',
  OUT_OF_RANGE: 'Choose a date within the displayed range.',
  TARGET_UNAVAILABLE: 'There is no recorded count for that hour. Select another eligible hour.',
  INSUFFICIENT_HISTORY: 'This hour is missing earlier observations. Select another eligible hour.',
  NOT_FOUND: 'The requested forecast or diagnostics could not be found.',
  RATE_LIMITED: 'Too many forecast requests. Wait before trying again.',
  MODEL_UNAVAILABLE: 'The replay model is temporarily unavailable.',
  DATABASE_UNAVAILABLE: 'Forecast storage is temporarily unavailable.',
  INTERNAL_ERROR: 'The service could not complete the request.',
  NETWORK_ERROR: 'The API could not be reached. Check the connection and try again.',
};

export class ApiError extends Error {
  constructor(public readonly code: string, public readonly retryAfter = 0) {
    super(Object.hasOwn(messages, code) ? messages[code] : messages.INTERNAL_ERROR);
  }
}

const base = (process.env.NEXT_PUBLIC_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');

export async function request<T>(path: Endpoint<T>, signal?: AbortSignal, body?: Record<string, string>): Promise<T> {
  try {
    const timeout = AbortSignal.timeout(15000);
    const response = await fetch(`${base}${path}`, {
      method: body ? 'POST' : 'GET',
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      cache: 'no-store',
    });
    if (!response.ok) {
      const payload = await response.json().catch(() => null) as { error?: { code?: string } } | null;
      const code = typeof payload?.error?.code === 'string' ? payload.error.code : 'INTERNAL_ERROR';
      const seconds = Number(response.headers.get('Retry-After'));
      throw new ApiError(code, Number.isFinite(seconds) ? Math.max(0, seconds) : 0);
    }
    return await response.json() as T;
  } catch (error) {
    if (error instanceof ApiError || signal?.aborted) throw error;
    throw new ApiError('NETWORK_ERROR');
  }
}

export function createForecast(hour: Hour, signal: AbortSignal) {
  return request(endpoint<Forecast>('/forecasts'), signal, { target_timestamp: hour });
}
