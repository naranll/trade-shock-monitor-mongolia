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
