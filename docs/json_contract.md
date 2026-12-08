# JSON contract of the website

`schema_version` is `"1"`. The checks are in `src/web_contract.py`; a file that fails them is not written. The contract began as `docs/slice1_plan.md` section 7; the fields the page needed were added on 2026-12-08. Where this file and the code disagree, the code is what runs: fix one of them.

## mutton_forecast.v1.json

Built by `src/web_export.py` from `data/clean/nso_prices_monthly.parquet`, `models/out/forecasts/mutton_national_2026-11.json` and `models/out/h5/`.

```text
schema_version
metadata
  is_fixture (false: real data; anything else shows a SAMPLE DATA tag)
  generated_at, label: "exploratory", model_card
  code_commit                     commit of the code that made the forecast, not of the export
  good: {id, name_mn, name_en, unit: "MNT/kg"}
  forecast_origin, target_month, horizon_months: 1
  data_vintage: [{table, source_file, source_updated | null, used_through | null, last_month, sha256}]
                      used_through: last month the forecast read; last_month: last month in the file
  preregistration: {version, amendments, commit}     as in force at the freeze commit, not today
  method: {model_id, model_label, why_chosen, interval_level: 0.8, interval_method}
  forecast_note                   what may be claimed for the target month
  forecast_source: {file, committed_in, frozen_at, scored, h5_commit}
evaluation (national)
  n_test_months, best_baseline (a model_id), level, coverage_floor
  methods: [{model_id, model_label, published, mse, mae, skill_vs_best_baseline | null, ci95 | null, coverage80}]
  hypotheses (H1..H5): [{id, good, role, status, skill, ci, ci_level, n_test_months, reading, short_reading, note}]
                      ci: the interval at this test's own registered level, ci_level (Amendment 5, item 33)
                      a test that was not run has status "not run" and null for the rest
  not_published: {model_id, model_label, why}
series: the national median and 22 units
  id (NSO geo_code; "national"), name_mn, name_en, level
  quality: {zero_change_share_36m, n_changes}
  summary: {n_months, first_month, last_month, latest_price_mnt, change_1m_pct,
            forecast_change_pct, forecast_change_range_pct, change_rank}
  history: [{month, price_mnt}]
  forecast: national only, null for units
    month, origin_price_mnt, model_id, model_label,
    price_mnt, lo80, hi80, point_dlog, lo80_dlog, hi80_dlog,
    baselines: [{model_id, model_label, price_mnt, lo80, hi80, point_dlog, lo80_dlog, hi80_dlog}]
  backtest: national only, null for units
    n_test_months, coverage80, mean_width_mnt, mean_width_dlog, skill_vs_last_value | null,
    predictions: [{month, price_mnt, lo80, hi80}]
```

Rules worth knowing:

- `model_id` is for code. The page shows `model_label` only.
- MNT forecasts are `origin_price_mnt x exp(log change)`. A backtest month uses the price of the month before it.
- `change_1m_pct`, `forecast_change_pct` and its 80% range are percent, 4 decimals. A change of exactly 0 means the price did not change.
- A baseline other than the best one has a `null` skill and interval: the H5 run computed none.
- M0 may be published only if its interval against the best baseline lies above zero. M1 is never published.
- Only the series with id `national` has the level `national`. A unit with a forecast is refused: the aimag forecast (slice 1 part 3) is not built.
- `skill_vs_last_value` is `null` in the real file: H5 computed no interval for it.
- The page shows the backtest width as `mean_width_dlog` (log change). `mean_width_mnt` averages years with very different price levels, so it is not shown.
- The H5 skill must equal 1 - MSE of M1 / MSE of M0, on the same number of test months.
- A test that was run is shown at its registered level: 96.7% for H1 to H3, 95% for the controls. The exporter reads H5's from `summary.json` (`h5.level`); it does not yet read result files of H1 to H4, which do not exist.
- A control's status must follow from its interval; the published method must be above the coverage floor; no `model_label` may equal its id.

## events.v1.json and mn_adm1.v1.json

Reference data, not model output, so they are separate files.

- Events: `schema_version, source_file, text_status ("proposed" | "approved"), card, events[]`.
- Map: GeoJSON `FeatureCollection` plus `card` and `attribution`; 22 features named by `geo_code`.
