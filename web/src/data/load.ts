/** Fetch the three JSON files and fail loudly if they are not what the page expects. */
import type { EventsFile, ForecastFile, MapFile, Series } from './types';

/** One place to change when the real export (mutton_forecast.v1.json) replaces the sample. */
export const FILES = {
  forecast: 'data/mutton_forecast.sample.v1.json',
  events: 'data/events.v1.json',
  map: 'data/mn_adm1.v1.json',
};

export interface Dashboard {
  forecast: ForecastFile;
  national: Series;
  units: Series[];
  events: EventsFile;
  map: MapFile;
}

async function fetchJson<T>(path: string): Promise<T> {
  const response = await fetch(import.meta.env.BASE_URL + path);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return (await response.json()) as T;
}

export async function loadDashboard(): Promise<Dashboard> {
  const [forecast, events, map] = await Promise.all([
    fetchJson<ForecastFile>(FILES.forecast),
    fetchJson<EventsFile>(FILES.events),
    fetchJson<MapFile>(FILES.map),
  ]);
  // The full contract is checked in Python before a file is written. These are the page's own needs.
  if (forecast.schema_version !== '1') throw new Error(`unknown schema_version ${forecast.schema_version}`);
  const national = forecast.series.find((s) => s.id === 'national');
  if (!national) throw new Error('the forecast file has no national series');
  const units = forecast.series.filter((s) => s.id !== 'national');
  const onMap = new Set(map.features.map((f) => f.properties.name));
  const missing = units.filter((u) => !onMap.has(u.id)).map((u) => u.id);
  if (missing.length || units.length !== onMap.size) {
    throw new Error(`map and forecast file do not hold the same units ${missing.join(', ')}`);
  }
  return { forecast, national, units, events, map };
}
