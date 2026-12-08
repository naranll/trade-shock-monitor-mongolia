/** The tables of the expanded right panel: methods, registered hypotheses and all units. */
import { Change } from './Change';
import { methodName, price, share, signed } from '../data/format';
import type { ForecastFile, Series } from '../data/types';

export function MethodTable({ file }: { file: ForecastFile }) {
  const { methods, n_test_months } = file.evaluation;
  const shown = file.metadata.method.name;
  return (
    <table className="data-table">
      <caption>
        National, {n_test_months} test months, log changes. Skill above 0 beats the best baseline.
      </caption>
      <thead>
        <tr>
          <th scope="col">Method</th>
          <th scope="col">MSE</th>
          <th scope="col">MAE</th>
          <th scope="col">Skill</th>
          <th scope="col">95% interval</th>
        </tr>
      </thead>
      <tbody>
        {methods.map((m) => (
          <tr key={m.name}>
            <th scope="row">
              {methodName(m.name)}
              {m.name === shown && <span className="tag"> (shown)</span>}
            </th>
            <td>{m.mse.toFixed(5)}</td>
            <td>{m.mae.toFixed(4)}</td>
            <td>{m.skill_vs_best_baseline === null ? 'best baseline' : signed(m.skill_vs_best_baseline, 2)}</td>
            <td>{m.ci95 ? `${signed(m.ci95[0], 2)}, ${signed(m.ci95[1], 2)}` : '—'}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function HypothesisTable({ file }: { file: ForecastFile }) {
  const rows = file.evaluation.hypotheses;
  if (!rows) return <p className="placeholder">H1 to H5: this data file does not carry their status yet.</p>;
  const missing = file.metadata.is_fixture !== false ? 'not in sample data' : 'not in this file';
  return (
    <table className="data-table">
      <caption>Pre-registered tests: does the FAO index add to the forecast?</caption>
      <thead>
        <tr>
          <th scope="col">Test</th>
          <th scope="col">Good</th>
          <th scope="col">Role</th>
          <th scope="col">Status</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((h) => (
          <tr key={h.id}>
            <th scope="row">{h.id}</th>
            <td>{h.good}</td>
            <td>{h.role}</td>
            <td>{h.status ?? missing}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

interface UnitTableProps {
  units: Series[];
  shownId: string;
  unit: string;
  level: string;
  onSelect: (id: string | null) => void;
}

export function UnitTable({ units, shownId, unit, level, onSelect }: UnitTableProps) {
  const ranked = [...units].sort(
    (a, b) => (a.summary.change_rank ?? 0) - (b.summary.change_rank ?? 0) || a.name_en.localeCompare(b.name_en),
  );
  return (
    <table className="data-table">
      <caption>
        All {units.length} units, price in {unit}. Select a unit by its name.
      </caption>
      <thead>
        <tr>
          <th scope="col">Unit</th>
          <th scope="col">Price</th>
          <th scope="col">Change</th>
          <th scope="col" className="wide-only">
            Forecast change
          </th>
          <th scope="col">{level} range</th>
          <th scope="col">
            Un&shy;changed months
          </th>
        </tr>
      </thead>
      <tbody>
        {ranked.map((u) => (
          <tr key={u.id} className={u.id === shownId ? 'selected' : undefined}>
            <th scope="row">
              <button
                type="button"
                className="row-button"
                aria-pressed={u.id === shownId}
                onClick={() => onSelect(u.id === shownId ? null : u.id)}
              >
                {u.name_en}
              </button>
            </th>
            <td>{price(u.summary.latest_price_mnt)}</td>
            <td className="nowrap">
              <Change value={u.summary.change_1m_pct} />
            </td>
            <td className="wide-only">
              <Change value={u.summary.forecast_change_pct} />
            </td>
            <td>
              {price(u.forecast.lo80)}–{price(u.forecast.hi80)}
            </td>
            <td>{share(u.quality.zero_change_share_36m)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
