# Interview card: from result files to chart

## 1. What it does
Python copies results and prices into small JSON files, and a static web page reads and draws them. The page shows how mutton prices changed by aimag in the latest month, and one national forecast for the month after.

## 2. Why this method
The data changes monthly, so static files are enough and every number on screen can be traced to a file and tested. The alternative, a backend with a database and an API, was rejected: it adds something to run and secure and answers no question that a monthly file cannot.

## 3. Data and window
- `web/public/data/mutton_forecast.v1.json`: NSO bone-in mutton prices in MNT per kg, 22 units and their median, 191 months, 2010-12 to 2026-10, with the frozen national forecast and the H5 results.
- `web/public/data/events.v1.json`: 4 entries from `data/reference/events_log.csv`. Their dates have different confidence levels and some are unverified. The wording of the notes is proposed and not yet approved.
- `web/public/data/mn_adm1.v1.json`: 22 boundaries (geoBoundaries ADM1, 2017, coordinates rounded to 3 decimals).
- The name matching between boundaries and NSO units is `data/reference/aimag_polygon.csv`, approved and tested. The test checks that names and codes are one-to-one, not that each polygon is the right place.

## 4. Baseline and result
The page itself estimates nothing. It shows the results of `models/out/h5/summary.json` and `models/out/forecasts/mutton_national_2026-11.json`; baselines, skill, intervals and test months are in the card `mutton_national_forecast`. No aimag has a forecast.

## 5. How it could be wrong
- Real events drawn over prices invite a causal reading. Guard: "Timing is context, not cause." The guard is only a sentence.
- An unchanged price may be carried forward, not a real observation of no change.
- A map of one month's changes shows differences that may be noise. No test says an aimag is unusual.
- The November forecast could be read as a test. Guard: the page says it is not a blind test and that one month is an anecdote.
- The page is static. After NSO publishes November it still says "not scored": the export cannot score yet, and it refuses a newer price table.
- The contract is checked when Python writes a file. The browser checks only the version, that the national forecast and backtest are there, and that units match the map.
- A hand edit of a JSON file would be caught by the tests only if the tests are run.
- The terms of reuse of the NSO price data have not been checked (`docs/data_sources.md`).

## 6. Learned or assumed?
Nothing is learned in this step. Chosen by hand: label positions, the 36-month chart window, and that `High` confidence means a solid marker and anything else a hollow one.

## 7. Hard questions
**How do you know a number on screen is right?** Follow it: the panel formats a field, the exporter copied the field from a result file or the clean price table, `src/web_contract.py` checks it, and `tests/test_web_export.py` compares the file with its sources.

**Does the timeline show that border closures move mutton prices?** No. It puts dates and a price on one axis. No effect is estimated, and timing alone cannot show cause.

**What happens when you click an aimag?** One value changes, the selected unit code. Every panel redraws from the series already in the file. Nothing is fetched or computed.

**Why not compute the changes in the browser?** Then the logic would live in two languages and only one would be tested against the data. The page only picks, counts and formats.

## 8. The 30-second version
"The pipeline writes versioned JSON from the clean price table and the saved model results, and refuses if they do not belong together. The site is static React and ECharts that only formats what is in those files."

To reproduce: `py -I scripts/build_web_data.py; py -I -m pytest tests/test_web_data.py tests/test_web_export.py -q; cd web; npm ci; npm run build; npm run check:ui`
