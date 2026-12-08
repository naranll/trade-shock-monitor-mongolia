/** Left panel: figures of the shown series, then all units ranked. When the right panel expands, an icon rail. */
import { Change } from './Change';
import { percentChange, share } from '../data/format';
import type { Metadata, Series } from '../data/types';

interface Props {
  meta: Metadata;
  /** The national median, or the selected unit. */
  shown: Series;
  units: Series[];
  onSelect: (id: string | null) => void;
  onCollapse: () => void;
}

export function SummaryPanel({ meta, shown, units, onSelect, onCollapse }: Props) {
  const ranked = [...units].sort(
    (a, b) => (a.summary.change_rank ?? 0) - (b.summary.change_rank ?? 0) || a.name_en.localeCompare(b.name_en),
  );
  const national = shown.level === 'national';
  // each of these buttons removes or hides itself, so focus is handed to something that stays
  const focus = (id: string) => document.getElementById(id)?.focus();
  const toNational = () => {
    onSelect(null);
    focus('map-panel');
  };
  const restore = () => {
    onCollapse();
    focus('expand-button');
  };
  return (
    <section className="panel area-left" aria-labelledby="summary-title">
      <div className="rail">
        <button type="button" onClick={restore} title="Restore summary panel" aria-label="Restore summary panel">
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path d="M2 2h12v12H2zM6 2v12M8.5 6l3 2-3 2z" />
          </svg>
        </button>
        {!national && (
          <button type="button" onClick={toNational} title="Back to national" aria-label="Back to national">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M2 8l6-5 6 5M4 7v7h8V7" />
            </svg>
          </button>
        )}
      </div>

      <div className="summary-full">
        <div className="title-row">
          <h2 id="summary-title">{national ? `National median of ${units.length} units` : shown.name_en}</h2>
          {!national && (
            <button type="button" className="small-button" onClick={toNational}>
              National
            </button>
          )}
        </div>
        <dl className="stats">
          <div>
            <dt>Change, {shown.summary.last_month}</dt>
            <dd>
              <Change value={shown.summary.change_1m_pct} />
            </dd>
          </div>
          <div>
            <dt>
              <span className="key key-forecast" aria-hidden="true" />
              Forecast, {meta.target_month}
            </dt>
            <dd>
              {shown.summary.forecast_change_pct === null ? (
                <span className="no-value">national only</span>
              ) : (
                <Change value={shown.summary.forecast_change_pct} />
              )}
              {shown.summary.forecast_change_range_pct && (
                <span className="stat-range">
                  {share(meta.method.interval_level)}: {percentChange(shown.summary.forecast_change_range_pct[0])} to{' '}
                  {percentChange(shown.summary.forecast_change_range_pct[1])}
                </span>
              )}
            </dd>
          </div>
          <div>
            <dt>Months of data</dt>
            <dd>{shown.summary.n_months}</dd>
          </div>
          <div>
            <dt>Last data month</dt>
            <dd>{shown.summary.last_month}</dd>
          </div>
        </dl>

        <h3 id="rank-title">Monthly change, {shown.summary.last_month}</h3>
        <div className="rank-scroll" tabIndex={0} role="region" aria-labelledby="rank-title">
          <table className="rank">
            <thead className="sr-only">
              <tr>
                <th scope="col">Rank</th>
                <th scope="col">Unit (select)</th>
                <th scope="col">Change on the month before</th>
              </tr>
            </thead>
            <tbody>
              {ranked.map((unit) => (
                <tr key={unit.id} className={unit.id === shown.id ? 'selected' : undefined}>
                  <td className="rank-number">{unit.summary.change_rank}</td>
                  <th scope="row">
                    <button
                      type="button"
                      className="row-button"
                      aria-pressed={unit.id === shown.id}
                      onClick={() => onSelect(unit.id === shown.id ? null : unit.id)}
                    >
                      {unit.name_en}
                    </button>
                  </th>
                  <td className="rank-change">
                    <Change value={unit.summary.change_1m_pct} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="footnote">= may be carried forward</p>
      </div>
    </section>
  );
}
