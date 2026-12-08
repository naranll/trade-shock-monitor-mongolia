# Interview card: from JSON to chart

## 1. What it does
Python writes the numbers into small JSON files, and a static web page reads and draws them. The page shows how mutton prices changed by aimag and a one-month forecast for the country or a selected aimag, currently with invented numbers and a visible SAMPLE DATA tag.

## 2. Why this method
The data changes monthly, so static files are enough and every number on screen can be traced to a file and tested. The alternative, a backend with a database and an API, was rejected: it adds something to run and secure and answers no question that a monthly file cannot.

## 3. Data and window
- `web/public/data/mutton_forecast.sample.v1.json`: **invented** prices in MNT per kg, 22 units and their median, 191 months, 2010-12 to 2026-10.
- `web/public/data/events.v1.json`: 4 real entries from `data/reference/events_log.csv`. Their dates have different confidence levels and some are unverified.
- `web/public/data/mn_adm1.v1.json`: 22 real boundaries (geoBoundaries ADM1, 2017, coordinates rounded to 3 decimals).
- The name matching between boundaries and NSO units is `data/reference/aimag_polygon.csv`, approved and tested. The test checks that names and codes are one-to-one, not that each polygon is the right place.

## 4. Baseline and result
**No result.** No file in `models/out/` feeds this page. The sample backtest applies a seasonal-naive rule to invented prices, month by month using earlier months only; the AR(1) and M0 scores and every 95% interval are simply made up. None of these figures may be quoted. The sample takes the path where M0 does not beat the best baseline, so the page can show that a baseline is published.

## 5. How it could be wrong
- A sample screenshot could be mistaken for a finding. Guard: the tag shows unless `is_fixture` is exactly `false`, and the timeline says its price line is sample data.
- Real events drawn over prices invite a causal reading. Guard: "Timing is context, not cause." The guard is only a sentence.
- An unchanged price may be carried forward, not a real observation of no change.
- Selecting an aimag invites reading its forecast as local knowledge. It is the national method applied to one series.
- The page and the real export may disagree on names (`M0` here, `m0` in `models/export.py`).
- The contract is checked when Python writes a file. The browser checks only the version and that units match the map.
- A hand edit of a JSON file would be caught by the tests only if the tests are run.

## 6. Learned or assumed?
Nothing is learned from data here. Assumed: the sample's price behaviour, label positions, the 36-month window, and that `High` confidence means a solid marker and anything else a hollow one.

## 7. Hard questions
**How do you know a number on screen is right?** Follow it: the panel formats a field, the field is checked by `src/web_contract.py` (for example, the monthly change is recomputed from the history), and the file is compared with what the builder produces. For sample data this shows consistency, not truth.

**Does the timeline show that border closures move mutton prices?** No. It puts dates and a price on one axis. No effect is estimated, the price shown is invented, and timing alone cannot show cause.

**What happens when you click an aimag?** One value changes, the selected unit code. Every panel redraws from the series already in the file. Nothing is fetched or computed.

**Why not compute the changes in the browser?** Then the logic would live in two languages and only one would be tested against the data. The page only picks, counts and formats.

## 8. The 30-second version
"The pipeline writes versioned JSON, and refuses to write it if it breaks a contract. The site is static React and ECharts that only formats what is in those files. Right now it runs on clearly labelled sample data, so the layout could be built before any real test was run."

To reproduce: `py -I scripts/build_web_data.py; py -I -m pytest tests/test_web_data.py -q; cd web; npm ci; npm run build; npm run check:ui`
