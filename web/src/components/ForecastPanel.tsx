/** Right panel: forecast of the shown series and how the method has done. It can expand to show the detail. */
import { useMemo } from 'react';
import { EChart } from './EChart';
import { CardLink } from './CardLink';
import { HypothesisTable, MethodTable, UnitTable } from './DetailTables';
import { forecastOption } from './forecastOption';
import { CHART_MONTHS, CLOSEUP_SHARE, CLOSEUP_SHARE_WIDE } from '../theme/layout';
import { methodName, price, share, signed, unitText } from '../data/format';
import type { ForecastFile, Series } from '../data/types';

interface Props {
  file: ForecastFile;
  /** The national median, or the selected unit. */
  shown: Series;
  units: Series[];
  expanded: boolean;
  onToggle: () => void;
  onSelect: (id: string | null) => void;
}

export function ForecastPanel({ file, shown, units, expanded, onToggle, onSelect }: Props) {
  const { metadata: meta, evaluation } = file;
  const national = shown.level === 'national';
  const forecast = shown.forecast;
  const level = share(meta.method.interval_level);
  const unit = unitText(meta.good.unit);
  const predictions = shown.backtest.predictions;
  const detail = expanded && !!predictions;
  const months = detail ? predictions.length : Math.min(CHART_MONTHS, shown.history.length);

  const option = useMemo(
    () =>
      forecastOption({
        series: shown,
        months,
        predictions: detail ? predictions : undefined,
        closeupShare: expanded ? CLOSEUP_SHARE_WIDE : CLOSEUP_SHARE,
        unit,
        level,
      }),
    [shown, months, detail, predictions, expanded, unit, level],
  );

  const history = shown.history.slice(-months);
  const m0 = evaluation.methods.find((m) => m.name === 'M0');
  const m0Reading = !m0?.ci95 ? '' : m0.ci95[0] > 0 ? 'above zero' : m0.ci95[1] < 0 ? 'below zero' : 'includes zero';

  const chart = (
    <EChart
      option={option}
      className="forecast-chart"
      label={
        `Line chart, ${shown.name_en} price in ${unit}, ${history[0].month} to ${meta.forecast_origin}` +
        `${detail ? ', with the backtest predictions and their range' : ''}, ` +
        `and a close-up of the forecast for ${forecast.month}. ` +
        `Last actual ${price(shown.summary.latest_price_mnt)}. Forecast ${price(forecast.price_mnt)}, ` +
        `${level} range ${price(forecast.lo80)} to ${price(forecast.hi80)}.`
      }
    />
  );

  const chartNotes = (
    <p className="chart-notes">
      <span>
        <span className="dot-key" aria-hidden="true" />
        Unchanged, may be carried forward
      </span>
      <CardLink card={meta.model_card} about="forecast chart" />
      {meta.is_fixture !== false && <span>Sample data. No model card yet; the link is the data card.</span>}
    </p>
  );

  const how = (
    <details className="how">
      <summary>Method and data</summary>
      <div className="how-body">
        <p>{meta.method.interval_method}</p>
        <p>Skill is 1 minus the ratio of squared errors to those of the method compared with.</p>
        <p>
          Pre-registration version {meta.preregistration.version}, amendments{' '}
          {meta.preregistration.amendments.join(', ')}. Code commit: {meta.code_commit}.
        </p>
        <p>Data: {meta.data_vintage.map((v) => `${v.table} (${v.source_file}, to ${v.last_month})`).join('; ')}.</p>
      </div>
    </details>
  );

  return (
    <section className="panel area-right" aria-labelledby="forecast-title">
      <div className="title-row">
        <h2 id="forecast-title">
          {national ? 'National' : shown.name_en} forecast for {meta.target_month}
        </h2>
        <button
          type="button"
          id="expand-button"
          className="small-button"
          aria-expanded={expanded}
          onClick={onToggle}
        >
          <span aria-hidden="true">{expanded ? '⇥ ' : '⇤ '}</span>
          {expanded ? 'Collapse' : 'Expand'}
        </button>
      </div>
      <div className="intro">
        <div>
          <p className="subtitle">
            {methodName(meta.method.name)}, {meta.label}, {meta.horizon_months} month ahead
          </p>
          <p className="subtitle">
            {national ? meta.method.why_chosen : 'One method for all units, chosen on the national result.'}
          </p>
        </div>
        <p className="headline">
          <span className="key key-forecast" aria-hidden="true" />
          <strong>{price(forecast.price_mnt)}</strong> {unit}
          <span className="range">
            {level} range {price(forecast.lo80)} to {price(forecast.hi80)}
          </span>
        </p>
      </div>

      {chart}
      {chartNotes}

      {!expanded && (
        <>
          <h3>How well it has done (skill above 0 is better)</h3>
          <dl className="evaluation">
            <dt>Test months</dt>
            <dd>{shown.backtest.n_test_months}</dd>
            <dt>{level} ranges that held the price</dt>
            <dd>{share(shown.backtest.coverage80)}</dd>
            <dt>Mean range width</dt>
            <dd>
              {price(shown.backtest.mean_width_mnt)} {unit}
            </dd>
            <dt>Skill against last value</dt>
            <dd>{signed(shown.backtest.skill_vs_last_value, 2)}</dd>
            {national && m0?.ci95 && m0.skill_vs_best_baseline !== null && (
              <>
                <dt>{methodName(m0.name)} skill against best baseline</dt>
                <dd>{signed(m0.skill_vs_best_baseline, 2)}</dd>
                <dd className="note">
                  95% interval {signed(m0.ci95[0], 2)} to {signed(m0.ci95[1], 2)}: {m0Reading}
                </dd>
              </>
            )}
            <dt>Unchanged months, last {shown.quality.n_changes}</dt>
            <dd>{share(shown.quality.zero_change_share_36m)}</dd>
          </dl>
          {how}
        </>
      )}

      {expanded && (
        <>
          {!predictions && <p className="placeholder">Backtest: this data file does not carry the predictions yet.</p>}
          <p className="subtitle">
            {national ? 'National' : shown.name_en} backtest: {shown.backtest.n_test_months} months, {level} range held
            the price in {share(shown.backtest.coverage80)}, mean width {price(shown.backtest.mean_width_mnt)} {unit},
            skill against last value {signed(shown.backtest.skill_vs_last_value, 2)}.
          </p>
          <p className="scroll-hint">
            Scroll below for method scores, H1 to H5, then all {units.length} units.
          </p>
          <div className="detail-lower">
            <div className="detail-box" tabIndex={0} role="region" aria-label="Evaluation tables">
              <MethodTable file={file} />
              <HypothesisTable file={file} />
              {how}
            </div>
            <div className="detail-box" tabIndex={0} role="region" aria-label="Table of all units">
              <UnitTable units={units} shownId={shown.id} unit={unit} level={level} onSelect={onSelect} />
            </div>
          </div>
        </>
      )}
    </section>
  );
}
