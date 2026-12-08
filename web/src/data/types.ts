/**
 * The shape of the JSON files. Mirrors docs/slice1_plan.md section 7 (checked in Python by
 * src/web_contract.py). Fields marked PROPOSED are not in that contract yet.
 */
export interface Metadata {
  is_fixture: boolean; // PROPOSED
  model_card?: string; // PROPOSED: path of the card the forecast charts link to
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
    last_month: string;
    sha256: string | null;
  }[];
  preregistration: { version: number; amendments: number[]; commit: string };
  method: { name: string; why_chosen: string; interval_level: number; interval_method: string };
}

export interface EvaluationMethod {
  name: string;
  mse: number;
  mae: number;
  skill_vs_best_baseline: number | null;
  ci95: [number, number] | null;
}

export interface Prediction {
  month: string;
  price_mnt: number;
  lo80: number;
  hi80: number;
}

export interface Hypothesis {
  id: string;
  good: string;
  role: string;
  status: string | null;
}

export interface Series {
  id: string;
  name_mn: string;
  name_en: string; // PROPOSED
  level: 'national' | 'aimag' | 'capital';
  quality: { zero_change_share_36m: number; n_changes: number };
  summary: {
    // PROPOSED: so that the page never computes a statistic itself
    n_months: number;
    first_month: string;
    last_month: string;
    latest_price_mnt: number;
    change_1m_pct: number;
    forecast_change_pct: number;
    change_rank: number | null;
  };
  history: { month: string; price_mnt: number }[];
  forecast: { month: string; price_mnt: number; lo80: number; hi80: number };
  backtest: {
    n_test_months: number;
    coverage80: number;
    mean_width_mnt: number;
    skill_vs_last_value: number;
    predictions?: Prediction[]; // PROPOSED
  };
}

export interface ForecastFile {
  schema_version: string;
  metadata: Metadata;
  evaluation: { n_test_months: number; methods: EvaluationMethod[]; hypotheses?: Hypothesis[] /* PROPOSED */ };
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
  text_status?: string; // "proposed" until the owner approves the reader-facing wording
  card?: string;
  events: TradeEvent[];
}

export interface MapFile {
  type: 'FeatureCollection';
  card?: string;
  attribution: string;
  features: {
    type: 'Feature';
    properties: { name: string; name_en: string; name_mn: string; label_point: [number, number] };
    geometry: { type: 'MultiPolygon'; coordinates: number[][][][] };
  }[];
}
