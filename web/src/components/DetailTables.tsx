/** The tables of the right panel: the target month by method, scores, registered tests and all units. */
import { Change } from './Change';
import { levelText, price, share, signed } from '../data/format';
import type { Evaluation, ForecastRow, Series } from '../data/types';

const interval = (ci: [number, number], digits: number) => `${signed(ci[0], digits)} to ${signed(ci[1], digits)}`;

/** The published forecast and the baselines, as monthly log changes and as prices. */
export function TargetTable({ rows, month, level }: { rows: ForecastRow[]; month: string; level: string }) {
  return (
    <table className="data-table">
      <caption>National median forecasts for {month}: monthly log change and MNT per kg, first row published</caption>
      <thead>
        <tr>
          <th scope="col">Method</th>
          <th scope="col">Log change</th>
          <th scope="col">{level} range</th>
          <th scope="col">Price</th>
          <th scope="col">{level} range</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.model_id}>
            <th scope="row">{r.model_label}</th>
            <td>{signed(r.point_dlog, 3)}</td>
            <td>{interval([r.lo80_dlog, r.hi80_dlog], 3)}</td>
            <td>{price(r.price_mnt)}</td>
            <td>
              {price(r.lo80)}–{price(r.hi80)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function MethodTable({ evaluation, level }: { evaluation: Evaluation; level: string }) {
  const best = evaluation.methods.find((m) => m.model_id === evaluation.best_baseline)!;
  return (
    <>
      <table className="data-table">
        <caption>
          National backtest, {evaluation.n_test_months} months, log changes. Skill is against the best baseline,{' '}
          {best.model_label}; above 0 is better.
        </caption>
        <thead>
          <tr>
            <th scope="col">Method</th>
            <th scope="col">MSE</th>
            <th scope="col">MAE</th>
            <th scope="col">Skill</th>
            <th scope="col">{share(evaluation.level)} interval</th>
            <th scope="col">{level} range held</th>
          </tr>
        </thead>
        <tbody>
          {evaluation.methods.map((m) => (
            <tr key={m.model_id}>
              <th scope="row">
                {m.model_label}
                {m.published && <span className="tag"> (published)</span>}
              </th>
              <td>{m.mse.toFixed(5)}</td>
              <td>{m.mae.toFixed(4)}</td>
              <td>
                {m.skill_vs_best_baseline !== null
                  ? signed(m.skill_vs_best_baseline, 2)
                  : m === best
                    ? 'reference'
                    : '—'}
              </td>
              <td>{m.ci95 ? interval(m.ci95, 2) : '—'}</td>
              <td>{share(m.coverage80)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="table-note">
        — not computed. {evaluation.not_published.model_label} is not published: {evaluation.not_published.why}.
      </p>
    </>
  );
}

export function HypothesisTable({ evaluation }: { evaluation: Evaluation }) {
  const run = evaluation.hypotheses.filter((h) => h.skill !== null && h.ci !== null);
  return (
    <>
      <table className="data-table">
        <caption>Pre-registered tests of an FAO index as an extra input, good by good</caption>
        <thead>
          <tr>
            <th scope="col">Test</th>
            <th scope="col">Good</th>
            <th scope="col">Role</th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          {evaluation.hypotheses.map((h) => (
            <tr key={h.id}>
              <th scope="row">{h.id}</th>
              <td>{h.good}</td>
              <td>{h.role}</td>
              <td>{h.status}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {run.map((h) => (
        <p key={h.id} className="table-note">
          {h.id}, {h.good}: skill with the FAO index against without it {signed(h.skill!, 3)},{' '}
          {levelText(h.ci_level!)} interval {interval(h.ci!, 3)}, {h.n_test_months} test months. {h.note}{' '}
          {h.reading}
        </p>
      ))}
    </>
  );
}

interface UnitTableProps {
  units: Series[];
  shownId: string;
  unit: string;
  onSelect: (id: string | null) => void;
}

export function UnitTable({ units, shownId, unit, onSelect }: UnitTableProps) {
  const ranked = [...units].sort(
    (a, b) => (a.summary.change_rank ?? 0) - (b.summary.change_rank ?? 0) || a.name_en.localeCompare(b.name_en),
  );
  return (
    <table className="data-table">
      <caption>
        All {units.length} units, price in {unit}. No forecast by unit. Select a unit by its name.
      </caption>
      <thead>
        <tr>
          <th scope="col">Unit</th>
          <th scope="col">Price</th>
          <th scope="col">Change</th>
          <th scope="col">Unchanged months, last {units[0].quality.n_changes}</th>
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
            <td>{share(u.quality.zero_change_share_36m)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
