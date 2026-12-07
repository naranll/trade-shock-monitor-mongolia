---
name: viz-style
description: Visual style and chart rules for the dark, minimal Mongolia dashboard (map home page, gauges, arcs, column maps). Use when building any chart, map, page layout or component in web/.
---

# Visual style

Look: big-screen dark dashboards (see `design/refs/`). Minimal text, few colours, clear hierarchy. The first draft should feel almost empty.

## Tokens
- Background `#050B16`; panels are glass: translucent fill, 1px border, no heavy shadows.
- Accent cyan `#4FD1FF`. Risk red `#FF5A5F`, used only for risk. One more muted tone for secondary data.
- Tabular numerals for all numbers. Glow only on the single most important data element per view.
- Text sizes: one large number per card, one small label. No paragraphs on dashboard pages.

## Layout
- Home: full-screen dark map with a small dashboard glimpse; one clear button to the main dashboard.
- Main dashboard: a grid of at most 6 panels per screen. Each panel answers one question.
- Phone: one column; map first.

## Chart rules
- No default chart styling. Remove gridlines that carry no information. Direct labels instead of legends where possible.
- Prefer: arc map for partner flows, column map for checkpoint tonnes, ring gauges for headline shares, gradient lines for price series.
- Always show uncertainty: interval bands on forecasts and simulator outputs.
- Label scenario outputs "scenario, not forecast". Mark each simulator link "learned" or "assumed".
- Colour is never the only signal. Keep contrast at WCAG AA or better.
- Each chart has a "how this was made" link to its model card.

## Stack
React + TypeScript + Vite; MapLibre with deck.gl (ArcLayer, ColumnLayer); ECharts for lines and rings; framer-motion for restrained motion. The site reads static JSON from `models/out/`. No backend.

## Before saying a view is done
Screenshot it at desktop and phone widths and check text overflow, contrast and empty-state behaviour.
