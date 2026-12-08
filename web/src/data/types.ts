/**
 * The shape of the JSON files. Mirrors docs/json_contract.md (checked in Python by src/web_contract.py).
 * `model_id` is for code only: the page shows `model_label`.
 */
export interface Metadata {
  is_fixture: boolean;
  model_card: string;
  generated_at: string;
  code_commit: string;
  label: 'exploratory';
  good: { id: string; name_mn: string; name_en: string; unit: string };
  forecast_origin: string;
  target_month: string;
  horizon_months: number;
  data_vintage: {
    table: string;
    source_file: string;
    source_updated: string | null;
    /** Last month the forecast read; null if it read none. The file itself may reach further. */
    used_through: string | null;
    last_month: string;
    sha256: string | null;
  }[];
  preregistration: { version: number; amendments: number[]; commit: string };
  method: { model_id: string; model_label: string; why_chosen: string; interval_level: number; interval_method: string };
  forecast_note: string;
  forecast_source: { file: string; committed_in: string; frozen_at: string; scored: boolean; h5_commit: string };
}

export interface EvaluationMethod {
  model_id: string;
  model_label: string;
  published: boolean;
  mse: number;
  mae: number;
  skill_vs_best_baseline: number | null;
  ci95: [number, number] | null;
  coverage80: number;
}

export interface Hypothesis {
  id: string;
  good: string;
  role: string;
  status: string;
  skill: number | null;
  /** The interval at this test's own registered level: 0.95 for the controls, about 0.967 for H1 to H3. */
  ci: [number, number] | null;
  ci_level: number | null;
  n_test_months: number | null;
  reading: string | null;
  short_reading: string | null;
  note: string | null;
}

export interface Evaluation {
  n_test_months: number;
  best_baseline: string;
  level: number;
  coverage_floor: number;
  methods: EvaluationMethod[];
  hypotheses: Hypothesis[];
  not_published: { model_id: string; model_label: string; why: string };
}

export interface Prediction {
  month: string;
  price_mnt: number;
  lo80: number;
  hi80: number;
}

export interface ForecastRow {
  model_id: string;
  model_label: string;
  price_mnt: number;
  lo80: number;
  hi80: number;
  point_dlog: number;
  lo80_dlog: number;
  hi80_dlog: number;
}

export interface Forecast extends ForecastRow {
  month: string;
  origin_price_mnt: number;
  baselines: ForecastRow[];
}

export interface Backtest {
  n_test_months: number;
  coverage80: number;
  mean_width_mnt: number;
  mean_width_dlog: number;
  skill_vs_last_value: number | null;
  predictions: Prediction[];
}

export interface Series {
  id: string;
  name_mn: string;
  name_en: string;
  level: 'national' | 'aimag' | 'capital';
  quality: { zero_change_share_36m: number; n_changes: number };
  summary: {
    n_months: number;
    first_month: string;
    last_month: string;
    latest_price_mnt: number;
    change_1m_pct: number;
    forecast_change_pct: number | null;
    forecast_change_range_pct: [number, number] | null;
    change_rank: number | null;
  };
  history: { month: string; price_mnt: number }[];
  /** Only the national median has a forecast: the aimag forecast is not built. */
  forecast: Forecast | null;
  backtest: Backtest | null;
}

export interface ForecastFile {
  schema_version: string;
  metadata: Metadata;
  evaluation: Evaluation;
  series: Series[];
}

export interface TradeEvent {
  id: string;
  name: string;
  start: string;
  start_precision: 'day' | 'month' | 'year';
  start_confidence: string;
  end: string | null;
  end_precision: 'day' | 'month' | 'year' | null;
  end_confidence: string | null;
  products: string;
  sources: string[];
  note: string;
}

export interface EventsFile {
  schema_version: string;
  source_file: string;
  text_status: string; // "proposed" until the owner approves the reader-facing wording
  card: string;
  events: TradeEvent[];
}

export interface MapFile {
  type: 'FeatureCollection';
  card: string;
  attribution: string;
  features: {
    type: 'Feature';
    properties: { name: string; name_en: string; name_mn: string; label_point: [number, number] };
    geometry: { type: 'MultiPolygon'; coordinates: number[][][][] };
  }[];
}
