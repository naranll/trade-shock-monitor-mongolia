---
name: ts-validation
description: Validate any forecast, regression or classifier on time-ordered data with walk-forward splits, baselines, skill scores and bootstrap intervals. Use whenever a model is trained on prices or trade series.
---

# Time-series validation

Rigor is the point of this project. A model without a baseline and a leakage check is not finished.

## The pre-registration governs
Read `docs/preregistrations.md`, including every amendment, before any validation task.
- For a pre-registered test, its rules replace the defaults below: metric, window, horizon, interval level, bootstrap and pass rule.
- If this skill, a plan or the code disagrees with it, it wins. Say that they disagree.
- Never edit it in place. A change is a dated amendment, committed before the analysis it affects is run. Draft the text and let the owner commit it.
- Do not run a pre-registered test, on real data, without the owner's approval. Build and debug on made-up series.
- A new modelling slice (for example clusters or the stress classifier) needs its own amendment before any fit.
- Anything not listed there is exploratory and is labelled so wherever it appears.

## The harness: `models/validation.py` and `models/features.py` (reuse, do not copy)
- Expanding-window walk-forward, one step at a time. For horizon h, predict month t+h using data up to t only.
- **Fit everything on the training window only:** scalers, imputers, class thresholds (for example the spike cut-off), cluster centres, feature selection, penalties.
- **Lag all drivers** so each feature is known at prediction time. Assert this in a test.
- **Direct multi-step:** one model per horizon, not recursive forecasting.

## Pre-registered price tests (summary; the file is the authority)
- 60-month initial window, 1-month horizon, skill = 1 - MSE(M1) / MSE(M0).
- Moving-block bootstrap: blocks of 6, 5000 resamples. 96.7% interval for H1-H3, 95% for the controls H4-H5.
- Usefulness: skill against the best of seasonal naive, last value and AR(1).
- MAE and MASE may be reported as descriptive extras. They decide nothing.

## Defaults for exploratory work only
- Minimum training window 18 months.
- Baselines: seasonal naive, last value, AR(1) on the log change. For classifiers: the base rate and a seasonal rule.
- Regression: MAE and MASE, skill = 1 - MAE_model / MAE_baseline.
- Classification: PR-AUC and a calibration plot. Do not report accuracy on rare spikes.
- Intervals: quantile regression or conformal intervals. Report empirical coverage of the nominal 80% interval.
- Bootstrap the difference in MAE (resample test months in blocks), report the 90% interval. If it includes zero, say "no detectable gain".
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
