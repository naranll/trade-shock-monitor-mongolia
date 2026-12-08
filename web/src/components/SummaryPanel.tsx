import { ARROW, DIRECTION_WORD, direction, percentChange } from '../data/format';
import type { Metadata, Series } from '../data/types';

function Change({ value }: { value: number }) {
  const way = direction(value);
  return (
    <>
      <span className={`arrow arrow-${way}`} aria-hidden="true">
        {ARROW[way]}
      </span>{' '}
      {percentChange(value)}
      <span className="sr-only"> ({DIRECTION_WORD[way]})</span>
    </>
  );
}

interface Props {
  meta: Metadata;
  national: Series;
  units: Series[];
}

export function SummaryPanel({ meta, national, units }: Props) {
  const ranked = [...units].sort(
    (a, b) => (a.summary.change_rank ?? 0) - (b.summary.change_rank ?? 0) || a.name_en.localeCompare(b.name_en),
  );
  return (
    <section className="panel area-left" aria-labelledby="summary-title">
      <h2 id="summary-title">National median of {units.length} units</h2>
      <dl className="stats">
        <div>
          <dt>Change, {national.summary.last_month}</dt>
          <dd>
            <Change value={national.summary.change_1m_pct} />
          </dd>
        </div>
        <div>
          <dt>
            <span className="key key-forecast" aria-hidden="true" />
            Forecast change, {meta.target_month}
          </dt>
          <dd>
            <Change value={national.summary.forecast_change_pct} />
          </dd>
        </div>
        <div>
          <dt>Months of data</dt>
          <dd>{national.summary.n_months}</dd>
        </div>
        <div>
          <dt>Last data month</dt>
          <dd>{national.summary.last_month}</dd>
        </div>
      </dl>

      <h3 id="rank-title">Monthly change, {national.summary.last_month}</h3>
      <div className="rank-scroll" tabIndex={0} role="region" aria-labelledby="rank-title">
        <table className="rank">
          <thead className="sr-only">
            <tr>
              <th scope="col">Rank</th>
              <th scope="col">Unit</th>
              <th scope="col">Change on the month before</th>
            </tr>
          </thead>
          <tbody>
            {ranked.map((unit) => (
              <tr key={unit.id}>
                <td className="rank-number">{unit.summary.change_rank}</td>
                <th scope="row">{unit.name_en}</th>
                <td className="rank-change">
                  <Change value={unit.summary.change_1m_pct} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="footnote">= may be carried forward</p>
    </section>
  );
}
