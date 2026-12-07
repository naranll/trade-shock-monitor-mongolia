---
name: ts-validation
description: Validate any forecast, regression or classifier on time-ordered data with walk-forward splits, baselines, skill scores and bootstrap intervals. Use whenever a model is trained on prices or trade series.
---

# Time-series validation

Rigor is the point of this project. A model without a baseline and a leakage check is not finished.

## The harness (build once in `models/validation.py`, reuse everywhere)
- **Expanding-window walk-forward.** Minimum training window (default 18 months). Step forward one month. For horizon h, predict month t+h using data up to t only.
- **Fit everything on the training window only:** scalers, imputers, class thresholds (for example the spike cut-off), cluster centres, feature selection.
- **Lag all drivers** so each feature is known at prediction time. Assert this in a test.
- **Direct multi-step:** one model per horizon (1 and 3 months), not recursive forecasting.

## Baselines (always)
- Seasonal naive (same month last year, when available).
- Last value.
- AR(1) on the log change.
For classifiers: the base rate, and a seasonal rule.

## Metrics
- Regression: MAE and MASE. Skill score = 1 - MAE_model / MAE_baseline.
- Classification: PR-AUC and a calibration plot. Do not report accuracy on rare spikes.
- Intervals: quantile regression or conformal intervals. Report empirical coverage of the nominal 80% interval.

## Uncertainty about the evaluation itself
- State the number of test windows.
- Bootstrap the difference in MAE between model and baseline (resample test months in blocks) and report the 90% interval. If it includes zero, say "no detectable gain".
- Stochastic models: run at least 5 seeds and show the spread.

## Event backtests ("model 1, shock, model 2")
Train before the event, evaluate through it, retrain after it, and compare. Save results to `models/out/backtests/` with the event name and date range.

## Leakage checklist (tick each before reporting)
- [ ] Random shuffling nowhere
- [ ] Thresholds, scalers and centres fitted on the training window only
- [ ] Features lagged and dated correctly
- [ ] The same split used for every model being compared
- [ ] No test data in hyperparameter tuning

## Output of a validation task
A table of model vs baselines with skill scores and intervals, the number of windows, the leakage checklist, and a sentence saying plainly whether the model beat the baseline.
