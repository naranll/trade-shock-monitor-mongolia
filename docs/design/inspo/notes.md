# Design references and requirements for the web dashboard

Read this file and every image in this folder before writing any UI.
First list five things you will take from the images and three things you will deliberately not take. Then build.

The images are references for structure and mood only. Do not copy any one of them.

## What I like and dislike in each image (my own words, summarised)

| File                          | Like                                                                                                                                                                                    | Dislike                                                                                 |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| `01_supply_chain.jpg`         | Colour scheme where each kind of thing has its own colour. The frame around the whole dashboard. A narrow panel on each side. One informative panel along the bottom. Not over-minimal. | Slightly more visually overwhelming than I want. Tone it down.                          |
| `02_realestate.gif`           | **Best structure overall.** Position and size of the map and the panels. Nothing crowded along the top of the page.                                                                     | The dark swirl image at top-left does not fit the design. The bottom panel looks empty. |
| `03_exam_platform.jpg`        | Good positioning. Balanced amount, content and spacing of the charts.                                                                                                                   | The colour scheme is monotone. The bottom panel looks empty.                            |
| `04_sales_cards.jpg`          | The home screen is interactive: the right panel can expand to show more detailed charts, and the left panel gets smaller when that happens.                                             | Too many small cards.                                                                   |
| `05_trade_globe_province.jpg` | Selecting a province on the map shows its information, as in the middle picture of the three (selected region highlighted, others dimmed, ranked pins with values).                     | The globe, and the 3D look.                                                             |
| `06_command_globe.jpg`        | The seamless, clean look: flat panels, no decorative frames.                                                                                                                            | The 3D earth.                                                                           |

## Two views

A switch in the title bar toggles between them. Same frame, same palette.

### View 1: Home (Level 2, aimag price response)

Layout, following image 02:

- Title bar only across the top. Project name, "data as of YYYY-MM", the view switch. No KPI row and no widgets on top.
- Left panel, narrow: national summary (latest national median change, forecast change, months of data, last data month) and a small ranked list of aimags by price change.
- Centre, largest: Mongolia map by aimag, 22 units. Fill colour = latest mutton price change.
- Right panel, narrow: forecast chart with the 80% interval, and a small evaluation summary.
- Bottom panel, full width, **informative, never empty**: a timeline of the disruption events from `data/reference/events_log.csv` drawn over the national mutton price series. Each event is a marker, hover shows the note, and the confidence shows in the marker style (solid = verified, hollow = unverified).

Interactions:

1. **Expand the right panel.** An expand button on the right panel widens it to about 60% of the screen. The map shrinks to fit, the left panel collapses to a thin icon rail, and the bottom panel stays. The expanded right panel shows detailed charts: forecast with backtest, evaluation table with H1-H5 status, and an aimag table. A collapse button restores the layout. Animate with a CSS grid transition of 200-300 ms.
2. **Select an aimag on the map.** Click highlights it, dims the others, and slightly zooms the map. A floating card on the map shows the name, latest price, change, rank among 22, and the zero-change flag. The left and right panels switch to that aimag. Clicking the empty map or a "National" button resets.
3. Ulaanbaatar is tiny as a polygon. Give it a pin and a label so it can be clicked.

### View 2: Partners (Level 1, supply chain)

- A **flat 2D world map**. No globe, no 3D.
- Mongolia highlighted. Partner countries sized or coloured by trade share. Thin lines from each partner to Mongolia, line width = share.
- Two side panels as clean as image 06: flat, thin borders, no corner brackets or glow. Left: ranked partner list. Right: the selected partner's product mix and its trend.
- Click a partner to fill both panels.
- World GeoJSON: Natural Earth (public domain). Country centroids are for partner markers only.
- Full data for this view comes later. Build it from a fixture with the same shape as the future JSON, and put a "SAMPLE DATA" tag on the screen while it is a fixture.

## Colours

Start from the sampled backgrounds of the images (approximate):

- Page: `#070815` to `#071029`
- Panel: `#0f1b37`, border `#1e3562`
- Base accent blue: `#376fae`, brighter `#3e7da9`

I want different colours for different kinds of things (image 01), without clutter. The rule is **one colour, one meaning, at most four meanings**:

- Blue: actual or history
- Amber `#f2b84b`: forecast or prediction
- Teal: supply side, partners, exports and imports
- Coral: stress: a price rise or a disruption event

Do not use glow gradients on every element. Use a soft glow only on the selected item. Always pair a colour with a sign, arrow or label so it is readable without colour.

## Do not build

- A decorative image or swirl anywhere on the page (the black-hole picture in image 02).
- An empty panel. If a panel has nothing meaningful to show yet, show a clearly labelled placeholder with what is coming and why.
- A live clock, weather, ticker, "online" light. Data is monthly and static, so show "data as of".
- A 3D map, globe, glowing rings, particle effects, corner-bracket frames.
- Invented KPIs. A tile exists only if the number is in the JSON. A fixture is allowed, with the SAMPLE DATA tag visible.
- "AI agent" language or network diagrams. This project has none.
- Many small cards (image 04). Few panels, each with a clear purpose.

## Chart rules

- Forecast is a line with an 80% band. Never a bare line.
- Backtest and forecast are visually different (solid vs dashed, plus a legend).
- Mark aimag-months that are carried forward (zero-change share) with a small marker. They are not real price movements.
- Axis labels are plain English with units.
- Text on panels must stay readable at low brightness on a projector.

## Build order

1. Home view with a fixture, no interactions yet. **Stop and show me a screenshot.**
2. Aimag selection and the expand/collapse of the right panel.
3. Partners view.

Commit nothing. Write `docs/notes/web_architecture.md` when done.
