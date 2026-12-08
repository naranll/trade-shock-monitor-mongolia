/** Bottom panel: logged events in lanes above the national median price, on one time axis. */
import { useCallback, type CSSProperties } from 'react';
import { EChart } from './EChart';
import { CardLink } from './CardLink';
import { color, type as font } from '../theme/tokens';
import { LABEL_FLIP_AT, TIMELINE_LEAD_MONTHS } from '../theme/layout';
import { eventDate, price, unitText } from '../data/format';
import type { Metadata, Series, TradeEvent } from '../data/types';

/** Space left and right of the plot, shared by the price chart and the event lanes. */
const PLOT_LEFT = 64;
const PLOT_RIGHT = 16;

const time = (date: string) => Date.parse(date.length === 7 ? `${date}-01` : date);

function monthsBefore(date: string, months: number): number {
  const d = new Date(time(date));
  return Date.UTC(d.getUTCFullYear(), d.getUTCMonth() - months, 1);
}

const markerClass = (confidence: string | null) => (confidence === 'High' ? 'marker solid' : 'marker hollow');

function dates(event: TradeEvent): string {
  const start = `Start ${eventDate(event.start, event.start_precision)} (confidence: ${event.start_confidence})`;
  if (!event.end) return `${start}. No end date: still running.`;
  return `${start}. End ${eventDate(event.end, event.end_precision!)} (confidence: ${event.end_confidence}).`;
}

const host = (url: string) => new URL(url.split(' ')[0]).hostname.replace(/^www\./, '');

/** The log's source list also holds one plain-text reference; only web addresses are named here. */
const sourceNames = (sources: string[]) => [...new Set(sources.filter((s) => s.startsWith('http')).map(host))];

const approximate = (event: TradeEvent) => event.start_precision !== 'day' || (!!event.end && event.end_precision !== 'day');

interface Props {
  meta: Metadata;
  national: Series;
  events: TradeEvent[];
  /** "proposed" while the owner has not approved the wording of the notes. */
  textStatus?: string;
  card?: string;
}

export function TimelinePanel({ meta, national, events, textStatus, card }: Props) {
  const proposed = textStatus !== 'approved';
  const first = events.reduce((a, e) => (e.start < a ? e.start : a), events[0]?.start ?? meta.forecast_origin);
  const from = Math.max(monthsBefore(first, TIMELINE_LEAD_MONTHS), time(national.history[0].month));
  const to = time(meta.target_month);
  const at = (date: string) => Math.min(1, Math.max(0, (time(date) - from) / (to - from)));
  const sample = meta.is_fixture !== false;
  const unit = unitText(meta.good.unit);

  const option = useCallback(() => {
    const axisText = { color: color.textSecondary, fontFamily: font.family, fontSize: font.small };
    const points = national.history.filter((h) => time(h.month) >= from);
    // axis from and to whole thousands around the data, with one tick half way, so the line is not squashed
    const low = Math.floor(Math.min(...points.map((h) => h.price_mnt)) / 1000) * 1000;
    const high = Math.ceil(Math.max(...points.map((h) => h.price_mnt)) / 1000) * 1000;
    return {
      grid: { left: PLOT_LEFT, right: PLOT_RIGHT, top: 8, bottom: 22 },
      tooltip: {
        trigger: 'axis',
        backgroundColor: color.raised,
        borderColor: color.borderStrong,
        textStyle: { color: color.textPrimary, fontFamily: font.family, fontSize: font.body },
        formatter: (items: { value: [number, number] }[]) => {
          const [when, value] = items[0].value;
          return `${new Date(when).toISOString().slice(0, 7)}: ${price(value)} ${unit}`;
        },
      },
      xAxis: {
        type: 'time',
        min: from,
        max: to,
        axisLabel: { ...axisText, hideOverlap: true },
        axisLine: { lineStyle: { color: color.borderStrong } },
        splitLine: { show: false },
      },
      yAxis: {
        type: 'value',
        min: low,
        max: high,
        interval: (high - low) / 2,
        axisLabel: { ...axisText, formatter: (v: number) => price(v) },
        splitLine: { lineStyle: { color: color.border } },
      },
      series: [
        {
          type: 'line',
          data: points.map((h, i) => {
            const value = [time(h.month), h.price_mnt];
            // the line is named where it starts, so it needs no legend
            return i === 0
              ? {
                  value,
                  symbol: 'circle',
                  symbolSize: 7,
                  label: {
                    show: true,
                    position: 'top',
                    align: 'left',
                    formatter: 'National median price',
                    color: color.textPrimary,
                    fontFamily: font.family,
                    fontSize: font.small,
                    textBorderColor: color.panel,
                    textBorderWidth: 3,
                  },
                }
              : { value, symbol: 'none' };
          }),
          showAllSymbol: true,
          itemStyle: { color: color.actual },
          lineStyle: { color: color.actual, width: 2 },
        },
      ],
    };
  }, [national, from, to, unit]);

  return (
    <section className="panel area-bottom" aria-labelledby="timeline-title">
      <div className="panel-head">
        <h2 id="timeline-title">Logged events and the national median price, {unit}</h2>
        <p className="marker-key">
          <span className="marker solid" aria-hidden="true" /> High confidence date
          <span className="marker hollow" aria-hidden="true" /> Lower confidence, still to be verified
          <span className="dash-key" aria-hidden="true" /> Dashed: date not known to the day
        </p>
        <p className="footnote">
          {sample
            ? 'Events are real entries of the events log. The price line is SAMPLE DATA. '
            : 'Price: NSO monthly averages, median of the units. '}
          Timing is context, not cause.{proposed ? ' Event notes are proposed text.' : ''}{' '}
          <CardLink card={card} about="timeline" />
        </p>
      </div>

      <ul className="lanes" style={{ marginLeft: PLOT_LEFT, marginRight: PLOT_RIGHT }}>
        {[...events]
          .sort((a, b) => a.start.localeCompare(b.start))
          .map((event) => {
          const left = at(event.start);
          const right = event.end ? at(event.end) : 1;
          const flip = left > LABEL_FLIP_AT;
          return (
            <li
              key={event.id}
              className={flip ? 'lane flip' : 'lane'}
              style={{ '--at': `${left * 100}%` } as CSSProperties}
            >
              <span
                className={approximate(event) ? 'span-line approximate' : 'span-line'}
                style={{ left: `${left * 100}%`, width: `${(right - left) * 100}%` }}
              />
              <span className={markerClass(event.start_confidence)} style={{ left: `${left * 100}%` }} />
              {event.end && (
                <span className={`${markerClass(event.end_confidence)} end`} style={{ left: `${right * 100}%` }} />
              )}
              <button
                type="button"
                className="event-name"
                style={flip ? { right: `${(1 - left) * 100}%` } : { left: `${left * 100}%` }}
                aria-describedby={`event-${event.id}`}
                onKeyDown={(e) => e.key === 'Escape' && e.currentTarget.blur()}
              >
                {event.name}
              </button>
              <div role="tooltip" id={`event-${event.id}`} className="event-card">
                <strong>{event.name}</strong>
                {proposed && <p className="proposed-tag">Proposed text, awaiting review</p>}
                <p>{dates(event)}</p>
                <p>Products: {event.products}</p>
                <p>{event.note}</p>
                <p>Sources: {sourceNames(event.sources).join(', ')}.</p>
              </div>
            </li>
          );
        })}
      </ul>

      <EChart
        option={option}
        className="timeline-chart"
        label={
          `Line chart of the national median price, ${new Date(from).toISOString().slice(0, 7)} to ` +
          `${meta.forecast_origin}${sample ? ', sample data' : ''}. The events are listed above it.`
        }
      />
    </section>
  );
}
