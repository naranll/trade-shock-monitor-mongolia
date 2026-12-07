# Pre-registration

Version 1, 2026-12-07. Committed before any forecasting model has been fitted to the NSO price series.

**How this file works.** After its first commit it is never edited in place. A change is made only as a dated entry in section 6 (Amendments), committed before the analysis it affects is run. Section 5 lists what the author had already seen when this was written.

## 0. Scope and timing

- **Forecast origin.** The origin is the last month with an NSO price (2026-10 at the time of writing). A feature may use only data published by the origin. FAO months and FX days after the origin are not used, even though the files contain them.
- **Data vintage.** The FAO file is the December 2026 release (data through 2026-11). Recent FAO months, meat especially, are revised in later releases, so results on this vintage are slightly easier than live forecasting.
- **FAO lag.** FAO features are lagged by at least 2 months. This is a robustness and transmission-time choice, not an availability limit, because FAO publishes about one month after the reference month.
- **Target.** The month-on-month log price change, delta-log p, of the national median across all 22 units in the NSO panel (21 aimags and Ulaanbaatar). Aimag-level results and results that exclude Ulaanbaatar are exploratory.
- **Horizon.** One month ahead for every pre-registered test. Longer horizons are exploratory.
- **Exchange rate.** The Bank of Mongolia USD/MNT series, monthly mean of daily rates, must start no later than 2010-01 before any model is fitted. The rate type is not labelled in the file and will be recorded in `data_sources.md`. If an earlier series cannot be obtained, an amendment will set the sample before the first fit.
- **Sample.** Initial training window of 60 months, expanding. The first forecast target is about 2016-02, which leaves about 130 forecast origins.

## 1. FAO index to Mongolian price

Model for each pair (ridge, penalty chosen on a fixed grid by blocked time-series cross-validation inside each training window only):

- **M0:** delta-log p on month-of-year dummies, delta-log p at lag 1, and the delta-log USD/MNT rate at lags 2, 3 and 6.
- **M1:** M0 plus the delta-log FAO sub-index (in USD) at lags 2, 3 and 6.

Lags are counted from the target month. M1 and M0 differ only by the FAO terms, so an FAO effect cannot come from the exchange rate.

| ID  | FAO index | NSO good                | Expectation                                                                                                                                        | Role             |
| --- | --------- | ----------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------- |
| H1  | Cereals   | first-grade flour       | Positive, but weaker than for imported finished goods, because flour is milled domestically and the pass-through is mainly through imported wheat. | Confirmatory     |
| H2  | Sugar     | sugar (HS 1701)         | Positive.                                                                                                                                          | Confirmatory     |
| H3  | Oils      | vegetable oil (HS 1512) | Positive.                                                                                                                                          | Confirmatory     |
| H4  | Dairy     | loose milk              | About zero. Milk is mostly domestic.                                                                                                               | Negative control |
| H5  | Meat      | mutton                  | Weak or zero. Mutton is exported mainly to markets that do not follow world benchmarks (see below).                                                | Negative control |

- **Import check for H2 and H3 (done, recorded 2026-12-07).** In `nso_trade_monthly`, sugar and vegetable oil imports are non-zero in 120 of 120 months of 2016-2025. Both pass. The HS 1512 label for vegetable oil is inferred from yearly tonnage against `trade_by_hs`, not from an NSO definition.
- **Export destinations for H5 (done, recorded 2026-12-07).** For 2016-2025, from `trade_hs_partner`: HS 0204 (sheep and goat meat), Iran 71%, Hong Kong 9%, Uzbekistan 7%. Beef (HS 0201 and 0202), Russia 68%, Uzbekistan 22%, Vietnam 4%. China is in neither top 3, which contradicts the FAO GIEWS brief. Shares move over time: Iran is 32% of mutton exports in January-October 2026. Beef is excluded from H5 because the panel has two beef series (bone-in and boneless thigh) and beef exports are small (9,058 thousand USD in total against 293,880 for mutton). Beef is exploratory.

**Test for each pair.**

- Walk-forward, one month ahead. Skill score = 1 - MSE(M1) / MSE(M0).
- Interval from a moving-block bootstrap over test months (block length 6, 5000 resamples).
- **Confirmatory pass (H1-H3):** the lower bound of the 96.7% two-sided interval is above zero. The hypotheses are one-directional, so this is a one-sided test at 0.05 / 3 = 0.0167 per test (Bonferroni for three tests). Power is limited with about 130 test months, so a failure means "not supported", not "no effect".
- **Control pass (H4, H5):** the 95% interval includes zero.

## 2. Other checks

**2.1 Interval coverage.** Each 80% prediction interval must cover at least 60% of walk-forward outcomes, pooled over all origins. Also report mean interval width.

**2.2 Usefulness.** A model counts as useful only if its skill score against the best of three baselines (seasonal naive, last value, AR(1)) has a bootstrap interval that excludes zero. Baselines are run on the same walk-forward folds.

**2.3 COVID window (descriptive, not confirmatory).** The window is fixed at 2020-02 to 2020-06. The outcome is the log ratio of coal export value (HS 2701, `nso_trade_monthly`) in the window against the same months of 2019. China took 95-98% of coal value in 2019-2020, so no partner split is needed. Monthly exports by partner are not available, so meat (HS 02) is excluded. The direction of the effect was known to the author before registration (the events log quotes a fall in coal exports), so this check cannot count as evidence for the model. When the simulator exists, its predicted value will be registered by amendment before the simulator is run. The pass rule is then that the observed log ratio lies inside the simulator's 80% interval.

**2.4 Livestock proxy.** The proxy must reach Spearman >= 0.7 against the national livestock-loss series, annual, 1996-2017 (n = 22), and a bootstrap 95% interval for the correlation is reported. The proxy's definition will be added by amendment before the correlation is computed, because the livestock and loss tables are not yet in `data/clean`.

## 3. Failure rules

| Test fails                                 | What I will do                                                                                                                                     |
| ------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Livestock proxy < 0.7                      | Drop the proxy as a shock-severity input. Report the correlation and use weather drivers only. Label livestock-loss severity as not validated.     |
| Interval coverage < 60%                    | Widen intervals by a factor fitted on training folds only. If coverage is still < 60%, show direction only and no intervals.                       |
| H1, H2 or H3 not supported                 | Report it as not supported (inconclusive, not evidence of no effect). Remove the FAO feature for that good. Do not retune lags or transformations. |
| H4 or H5 (control) shows a positive effect | Treat as evidence of shared trend or seasonality leakage. Label all FAO results unreliable until diagnosed. Do not change thresholds.              |
| Model not useful (2.2)                     | Publish the best baseline as the forecast and present the model as exploratory.                                                                    |
| COVID check fails                          | Report it in the project write-up as a failed validation. Do not change the window or the outcome.                                                 |

## 4. Not pre-registered

Anything not listed above is exploratory and is labelled as such wherever it appears. That includes aimag-level results, results excluding Ulaanbaatar, beef, extra lags, other goods, horizons longer than one month, initial training windows of 48 and 84 months (robustness runs), and any run that excludes months inside the flour-exemption windows (their dates are not yet verified).

## 5. What the author had seen before registration

- The import check for H2 and H3 and the export partner shares for H5, both recorded above.
- The China figures for coal and meat in four customs reports, and the events log's statement that H1 2020 coal exports fell 51.9% and total exports 29.5%.
- Descriptive analyses of the NSO price panel (flat runs, a level shift at 2022-08, the share of zero changes in mutton, weekly against monthly mutton prices). No forecasting model has been fitted to it.

## 6. Amendments

Each entry: date, what changed, why, and confirmation that the affected analysis had not yet been run.

**Amendment 1, 2026-12-08.** This version supersedes the short draft in commit 3829b78. Both were committed before any model was fitted. No rule in sections 0-5 has changed since this version was first committed.
