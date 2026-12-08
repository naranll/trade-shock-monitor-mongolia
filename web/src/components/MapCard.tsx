/** The floating card of the selected unit, on top of the map. */
import { Change } from './Change';
import { price, share } from '../data/format';
import type { Series } from '../data/types';

interface Props {
  unit: Series;
  nUnits: number;
  /** How many other units share its rank. */
  tied: number;
  priceUnit: string;
  side: 'left' | 'right';
  /** Used only on a small map, where the card spans its width. */
  edge: 'top' | 'bottom';
  onReset: () => void;
}

export function MapCard({ unit, nUnits, tied, priceUnit, side, edge, onReset }: Props) {
  const { summary, quality } = unit;
  return (
    <div className={`map-card map-card-${side} map-card-${edge}`} role="group" aria-label={`${unit.name_en}, selected`}>
      <div className="title-row">
        <h3>
          {unit.name_en} <span className="level">{unit.level}</span>
        </h3>
        <button type="button" className="small-button" onClick={onReset}>
          National
        </button>
      </div>
      <dl>
        <dt>
          Price, <span className="nowrap">{summary.last_month}</span>
        </dt>
        <dd>
          {price(summary.latest_price_mnt)} {priceUnit}
        </dd>
        <dt>Monthly change</dt>
        <dd>
          <Change value={summary.change_1m_pct} />
        </dd>
        <dt>Rank, 1 = top rise</dt>
        <dd>
          {summary.change_rank} of {nUnits}
          {tied > 0 && <span className="tie">, tied with {tied} more</span>}
        </dd>
        <dt>Unchanged, of {quality.n_changes} months</dt>
        <dd>{share(quality.zero_change_share_36m)}</dd>
      </dl>
      {summary.change_1m_pct === 0 && (
        <p className="flag">= Latest month unchanged: the price may be carried forward.</p>
      )}
    </div>
  );
}
