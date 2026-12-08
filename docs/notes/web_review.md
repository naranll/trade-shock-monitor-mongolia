# Review of the Home view, step 1

Two rounds, each by a fresh subagent that received only `notes.md`, the design brief, the desktop screenshot and the `web/` source. Neither could edit files; file fingerprints were identical after each. Findings are condensed here. The fixes made after round 2 have **not** been reviewed again.

## Round 1 (3 high, 7 medium, 13 low)

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | high | One-month forecast and 80% band unreadable | Fixed: close-up beside the history, same price scale |
| 2 | high | Event cards published working notes with unchecked figures | Fixed: public text lookup (needs approval); working notes no longer shipped; test added |
| 3 | high | Map names and values vanish below about 1278 px | Fixed: new breakpoints; 22 of 22 named at 1440, 1366, 1280, 1180 |
| 4 | medium | COVID card opened far from its name, unreachable | Fixed |
| 5 | medium | Hover recoloured a region towards the "rise" colour | Fixed: border only |
| 6 | medium | Hovering a marker or line did nothing | Fixed |
| 7 | medium | Chart values mouse-only; one label overclaimed | Label fixed; values left for step 2 tables |
| 8 | medium | Year-precision event drawn as exact | Fixed: dashed line and key |
| 9 | medium | Blue meant both "actual" and "rise" | Left in round 1; fixed after round 2 raised it as high |
| 10 | medium | "May be carried forward" only in one footnote | Fixed |
| 11 | low | Markers under 8 px | Fixed |
| 12 | low | Reason for the method hidden | Fixed |
| 13 | low | M0 and skill unexplained | Partly: heading and label |
| 14 | low | "Forecast" did not say it is a change | Fixed |
| 15 | low | Good not named in panel titles | Fixed in the map title |
| 16 | low | Minimal axis labels | Left: month labels are self-explanatory; unit is stated |
| 17 | low | Event lines under 3:1 | Fixed |
| 18 | low | Escape blurs the button | Left: step 2 covers interaction |
| 19 | low | COVID name may be cut off | Not observed at the five tested sizes |
| 20 | low | Map key did not match fills | Fixed |
| 21 | low | Orkhon pin against Bulgan label | Fixed: label moved |
| 22 | low | "M0", "95%" typed in components | Left: they mirror field names |
| 23 | low | Page derives some counts | Left: listed in `web_architecture.md` |

## Round 2 (1 high, 4 medium, 9 low)

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | high | Blue carries two meanings | Fixed: rise is neutral grey with an arrow; blue is "actual" only |
| 2 | medium | Events hard to relate to the price; thin price strip | Left: needs a taller bottom panel, which the ranked list's height competes with. Owner's call |
| 3 | medium | COVID name may be cut below 1280 px (calculated) | Left: not observed at 1280, 1180 or 390; widths between were not tested |
| 4 | medium | Some values only on hover | Left for step 2 tables |
| 5 | medium | Map fills weak without labels | Left: every unit has a sign and value; darker text contrast limits lighter fills |
| 6 | low | Forecast still small | Left |
| 7 | low | Two map labels near neighbours | Left |
| 8 | low | Map key wrong in a month with no falls or rises | Fixed |
| 9 | low | Gap between marker and card; Escape | Left for step 2 |
| 10 | low | "Change" did not say against what | Partly: list heading says monthly |
| 11 | low | M0 label typed and inconsistent | Fixed |
| 12 | low | Small end markers and buttons | Left |
| 13 | low | Dense ranked list on a projector | Left: all 22 fit without scrolling |
| 14 | low | Extra subtitle in the title bar | Fixed: removed |

Found by the engineer after round 2 and fixed: on a phone, a two-line event name covered its own markers.

## Step 2: selection and expand/collapse (0 high, 9 medium, 13 low)

One round, by a fresh subagent (not a fork) requested on Opus at medium effort, with `notes.md`, the brief, 16 screenshots and the `web/` source. It could not run the app. Fingerprints of 32 files were identical afterwards. The fixes below have **not** been reviewed again.

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | medium | Govisumber's label and Sükhbaatar's value read as one | Fixed, with a check that also found Bayankhongor against Övörkhangai (fixed) |
| 2 | medium | Selection card covers other units | Left: a floating card on the map covers something; every value is also in the list |
| 3 | medium | Forecast month missing from the close-up axis | Fixed, checked at every size |
| 4 | medium | Phone tables cut at the right | Fixed: text wraps, figures never split, forecast-change column dropped on phones |
| 5 | medium | Timeline price strip thin; events above it, not on it | Left: same as step 1, needs a taller bottom panel. Owner's call |
| 6 | medium | Backtest range almost invisible | Fixed: edge lines |
| 7 | medium | Names in the ranked list about 15 px tall | Left: 22 rows must fit; the map is the other route |
| 8 | medium | Focus lost after reset or collapse | Fixed and checked |
| 9 | medium | Unit table hidden at 1280; headers scroll away | Partly: headers stay, a line says what is below; the table is still below the fold |
| 10 | low | A selected unit's figures carry no "sample" word | Fixed |
| 11 | low | "How this was made" beside "no model card" | Fixed wording |
| 12 | low | Tied ranks not said | Fixed |
| 13 | low | Timeline axis has no unit; label crossed by its line | Left: unit is in the panel title |
| 14 | low | Card terms wrap mid-token | Partly: the date no longer splits |
| 15 | low | Narrow expanded: last table row cut by the scroll box | Left: normal for a scroll box |
| 16 | low | Timeline below the fold at 1280x720 | Left: the brief allows scrolling below 900 px |
| 17 | low | Small fall and unchanged fills similar | Left: glyphs differ |
| 18 | low | Sizes typed in CSS and components, not in tokens | Left: the brief says "all spacing and type", which overstates it; no colour or data value is typed |
| 19 | low | A change under 0.005% would show an unsigned zero | Left: needs a price step the data does not have |
| 20 | low | Proposed tag runs into the title; Escape | Tag fixed; Escape left |
| 21 | low | Arrow glyphs read aloud on the button | Fixed |
| 22 | low | "Hovsgel" spelling | Left: it is the boundary file's name; changing it is your call |

Found by the engineer after the review and fixed: the first phone fix split numbers across lines; a check for that was added.

## Real data (2 high, 6 medium, 4 low)

One round, by a fresh subagent that could read the diff, the source files and the screenshots, and could not edit. It traced histories, changes, unchanged shares, the 129 backtest months, the forecast and the scores to their sources and found them right. File fingerprints were identical afterwards. It could not run the browser checks. A second round checked these fixes (below).

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | high | The browser check for model ids could never fail: `\b` had been saved as a backspace byte | Fixed; the pattern is now tried on every id before use |
| 2 | high | "FX to 2026-11" under the November forecast suggests look-ahead | Fixed: the page says what the forecast read (prices 2026-10, FX 2026-09, no FAO value) |
| 3 | medium | The contract keyed national or unit on `level`, not `id` | Fixed and tested |
| 4 | medium | A selected unit, expanded, showed national forecasts not called national and without the statement | Fixed and checked |
| 5 | medium | Edited H5 outputs could pass the export | Fixed: both must be committed and clean; MAE, coverage and width are recomputed |
| 6 | medium | Contradictory files passed the contract | Fixed, except one: a skill outside its own interval is allowed, since a percentile interval need not contain the estimate |
| 7 | medium | H5 in the small panel did not say what it compares, or that it is weak | Fixed |
| 8 | medium | Forecast change shown with an arrow and no range | Fixed: 80% range beside it |
| 9 | low | Card: "did not help" too flat; "in advance" misleading | Fixed; the page also says the forecast was committed after November had ended |
| 10 | low | Page would break if a baseline were published | Fixed in code; no file exercises it |
| 11 | low | No tests for several refusals | Added |
| 12 | low | Skill against last value published without an interval | Fixed: left `null` |

Found by the engineer after the fixes: the right panel overflowed on the default view, which no browser check covered. Fixed, and the check added.

## Real data, second round (1 high, 2 medium, 7 low)

By another fresh subagent that could not edit. It found no wrong number on the page and no wrong-month or leakage error, and found that fix 1 above did not work and fixes 5 and 6 were partial. File fingerprints were identical afterwards. The fixes below have **not** been reviewed again.

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | high | The id check read glued text ("Expandm0"), so an id in the subtitle or the skill line passed | Fixed: text is read piece by piece. Tried by showing the id on purpose: the check failed |
| 2 | medium | A committed edit of the H5 outputs still passed the export | Fixed: unchanged since the freeze commit, and the summary must have the recorded hash. `predictions.csv` has no recorded hash and rests on Git history and the recomputed scores |
| 3 | medium | "Mean width 854 MNT" over ten years of other price levels made November look unusually uncertain | Fixed: both widths in log change (0.092 backtest, 0.073 November) |
| 4 | low | The contract accepted a wrong H5 skill or test count and an id as the unpublished model's label | Fixed and tested |
| 5 | low | A unit view showed the method notes without saying they are national | Fixed |
| 6 | low | Three browser checks were weaker than their names; none covered the unchanged-month flag | Fixed |
| 7 | low | No test showed that the builder calls its guards | Added |
| 8 | low | The card said the browser checks less than it does | Fixed |
| 9 | low | A chart label spilled out of the close-up on a phone | Fixed: shorter words in a narrow close-up |
| 10 | low | The H5 paragraph takes its interval level from check 2.2; H1 to H3 are registered at 96.7% | Open: no effect until they are run |

## Public readiness (4 high, 4 medium, 7 low)

2026-12-09. One round, by a fresh subagent that could not edit. Amendment 5 was committed while it worked; the first two findings come from that. All fifteen are fixed. The fixes below have **not** been reviewed again.

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | high | After Amendment 5, a rebuild would list it as governing a forecast frozen before it; two tests failed | The page and file give the pre-registration as in force at the freeze commit (amendments 1 to 4) |
| 2 | high | Amendment 5, item 33 names the fields `ci` and `ci_level` | Renamed in the hypothesis rows; method rows keep `ci95` |
| 3 | high | The README claimed a dashboard of trade and food-supply exposure, which is not built | Says what the page shows and that exposure is not built |
| 4 | high | The README said the export refuses a shallow clone; it did not | It refuses now, with a test |
| 5 | medium | "Everything on it is labelled exploratory" | Only the forecast is |
| 6 | medium | Wrong file named for the event wording | Corrected |
| 7 | medium | "Not scored until rebuilt": a rebuild cannot score | Says the export cannot score yet |
| 8 | medium | The README left out that the forecast was committed after November | Added |
| 9-15 | low | Old heading in `conftest.py`; tests that could not tell where the level comes from; "years" column of the partners note; preview with a base path; which script writes which screenshots; gaali.mn missing from the sources; FAO terms caveat missing from the footer | Fixed |

Done in the same change: one place for wording about the forecast and the FAO index, each test's own interval level, README sections to run and rebuild, a base path set by `BASE_PATH`, a switched-off GitHub Pages workflow, and a sources footer. The Partners view was not built (`partners_view_blocked.md`).

