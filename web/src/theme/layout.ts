/** Layout choices that are not data: where labels go and how much is drawn. */

/** Months of history in the forecast chart (docs/slice1_plan.md, "last 36 months"). */
export const CHART_MONTHS = 36;

/** One month is a few pixels among 36, so the forecast is drawn in a close-up beside the history. */
export const CLOSEUP_MONTHS = 3;
export const CLOSEUP_SHARE = 0.34;

/** Months of price shown before the first event in the timeline. */
export const TIMELINE_LEAD_MONTHS = 12;

/**
 * An event's name stands left of its start marker, so it does not hide the line showing how long it lasted.
 * Only an event starting closer than this share to the left edge has no room there.
 */
export const LABEL_FLIP_AT = 0.1;

/** Below this map width (px) only Ulaanbaatar is named; the ranked list names the rest. */
export const MAP_FULL_LABELS_MIN_WIDTH = 620;

export const CAPITAL_ID = '511';

/** Labels moved off their default point to avoid a neighbour: [longitude, latitude]. */
export const LABEL_NUDGE: Record<string, [number, number]> = {
  '263': [102.7, 48.85], // Bulgan, away from the Orkhon pin
};

/**
 * Units too small for a label inside. `label` is where the text goes and `leader` where its line stops,
 * short of the text; both are [longitude, latitude].
 */
export const OUTSIDE_LABELS: Record<string, { label: [number, number]; leader: [number, number] }> = {
  '511': { label: [110.4, 51.0], leader: [110.0, 50.45] }, // Ulaanbaatar
  '345': { label: [106.9, 51.6], leader: [106.82, 51.05] }, // Darkhan-Uul
  '261': { label: [103.4, 51.6], leader: [103.52, 51.05] }, // Orkhon
  '342': { label: [110.5, 45.65], leader: [109.85, 45.95] }, // Govisumber
};

/** Longitude shrink at Mongolia's latitude, so the map is not stretched sideways. */
export const MAP_ASPECT_SCALE = 0.68;
