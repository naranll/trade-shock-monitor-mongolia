/**
 * Right panel. National: the frozen forecast, the baselines and how the method has done.
 * A selected unit: its price history only, because no unit has a forecast. It can expand to show the detail.
 */
import { Fragment, useMemo } from 'react';
import { EChart } from './EChart';
import { CardLink } from './CardLink';
import { Change } from './Change';
import { HypothesisTable, MethodTable, TargetTable, UnitTable } from './DetailTables';
import { forecastOption } from './forecastOption';
import { CHART_MONTHS, CLOSEUP_SHARE, CLOSEUP_SHARE_WIDE } from '../theme/layout';
import { levelText, price, share, shortCommit, signed, unitText } from '../data/format';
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
  const { forecast, backtest } = shown;
  const level = share(meta.method.interval_level);
  const unit = unitText(meta.good.unit);
  const predictions = expanded ? backtest?.predictions : undefined;
  // expanded: the backtest months for the national series, everything there is for a unit
  const months = expanded
    ? (predictions?.length ?? shown.history.length)
    : Math.min(CHART_MONTHS, shown.history.length);

  const option = useMemo(
    () =>
      forecastOption({
        series: shown,
        months,
        predictions,
        closeupShare: expanded ? CLOSEUP_SHARE_WIDE : CLOSEUP_SHARE,
        unit,
        level,
      }),
    [shown, months, predictions, expanded, unit, level],
  );

  const history = shown.history.slice(-months);
  const published = evaluation.methods.find((m) => m.published)!;
  const best = evaluation.methods.find((m) => m.model_id === evaluation.best_baseline)!;
  const h5 = evaluation.hypotheses.find((h) => h.id === 'H5');

  const chart = (
    <EChart
      option={option}
      className="forecast-chart"
      label={
        `Line chart, ${shown.name_en} price in ${unit}, ${history[0].month} to ${meta.forecast_origin}` +
        `${predictions ? ', with the backtest predictions and their range' : ''}. ` +
        `Last actual ${price(shown.summary.latest_price_mnt)}.` +
        (forecast
          ? ` Close-up of the forecast for ${forecast.month}: ${price(forecast.price_mnt)}, ` +
            `${level} range ${price(forecast.lo80)} to ${price(forecast.hi80)}.`
          : ' No forecast for this unit.')
      }
    />
  );

  const anyUnchanged = history.some((h, i) => i > 0 && h.price_mnt === history[i - 1].price_mnt);
  const cardLink = <CardLink card={meta.model_card} about="forecast chart" />;
  // in the small panel the card link shares the last line, to save height
  const chartNotes = (expanded || anyUnchanged) && (
    <p className="chart-notes">
      {anyUnchanged && (
        <span>
          <span className="dot-key" aria-hidden="true" />
          Unchanged, may be carried forward
        </span>
      )}
      {expanded && cardLink}
    </p>
  );

  const usedThrough = (table: string) => meta.data_vintage.find((v) => v.table === table)?.used_through;
  const how = (
    <details className="how">
      <summary>Method and data</summary>
      <div className="how-body">
        {!forecast && <p>These notes are about the national median forecast. Single units have none.</p>}
        <p>{meta.method.why_chosen}.</p>
        <p>Interval: {meta.method.interval_method}.</p>
        <p>Skill is 1 minus the ratio of squared errors to those of the method compared with.</p>
        <p>
          When frozen, the forecast stood under pre-registration version {meta.preregistration.version}, amendments{' '}
          {meta.preregistration.amendments.join(', ')}. It was made with code at commit{' '}
          {shortCommit(meta.code_commit)}, committed in {shortCommit(meta.forecast_source.committed_in)}; H5 run at{' '}
          {shortCommit(meta.forecast_source.h5_commit)}.
        </p>
        <p>
          The forecast read prices to {usedThrough('nso_prices_monthly')}, the exchange rate to{' '}
          {usedThrough('fx_monthly')} and {usedThrough('fao_ffpi_monthly') ?? 'no'} FAO value (the FAO index is in no
          published model).
          {meta.data_vintage.map((v) => v.source_updated && ` NSO prices updated ${v.source_updated}.`)}
        </p>
      </div>
    </details>
  );

  const headline = forecast ? (
    <p className="headline">
      <span className="key key-forecast" aria-hidden="true" />
      <strong>{price(forecast.price_mnt)}</strong> {unit}
      <span className="range">
        {level} range {price(forecast.lo80)} to {price(forecast.hi80)}
      </span>
      <span className="range">
        Log change {signed(forecast.point_dlog, 3)} ({signed(forecast.lo80_dlog, 3)} to{' '}
        {signed(forecast.hi80_dlog, 3)}), from {price(forecast.origin_price_mnt)} in {meta.forecast_origin}
      </span>
    </p>
  ) : (
    <p className="headline">
      <strong>{price(shown.summary.latest_price_mnt)}</strong> {unit}
      <span className="range">
        Actual price in {shown.summary.last_month}, <Change value={shown.summary.change_1m_pct} /> on the month before
      </span>
    </p>
  );

  return (
    <section className="panel area-right" aria-labelledby="forecast-title">
      <div className="title-row">
        <h2 id="forecast-title">
          {forecast ? `National forecast for ${meta.target_month}` : `${shown.name_en}: price history`}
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
          {forecast ? (
            <>
              <p className="subtitle">
                {meta.method.model_label}, {meta.label}, {meta.horizon_months} month ahead,{' '}
                {meta.forecast_source.scored ? 'scored' : 'not scored yet'}
              </p>
              <p className="disclosure">{meta.forecast_note}</p>
            </>
          ) : (
            <p className="placeholder">
              No forecast for single units: the aimag forecast is not built yet. The {meta.target_month} forecast is for
              the national median only.
            </p>
          )}
        </div>
        {headline}
      </div>

      {chart}
      {chartNotes}

      {!expanded && (
        <>
          {forecast && (
            <p className="baselines">
              Baselines for {meta.target_month}:
              {forecast.baselines.map((b, i) => (
                <Fragment key={b.model_id}>
                  {i > 0 ? ' · ' : ' '}
                  <span className="nowrap">
                    {b.model_label} <strong>{price(b.price_mnt)}</strong>
                  </span>
                </Fragment>
              ))}
            </p>
          )}
          <dl className="evaluation">
            {backtest && (
              <>
                {published.ci95 && published.skill_vs_best_baseline !== null && (
                  <>
                    <dt>
                      {published.model_label} skill vs {best.model_label}, {evaluation.n_test_months} months (
                      {share(evaluation.level)} interval)
                    </dt>
                    <dd>
                      {signed(published.skill_vs_best_baseline, 2)} ({signed(published.ci95[0], 2)} to{' '}
                      {signed(published.ci95[1], 2)})
                    </dd>
                  </>
                )}
                <dt>{level} ranges that held the price</dt>
                <dd>{share(backtest.coverage80)}</dd>
                {h5?.skill != null && h5.ci && h5.ci_level != null && (
                  <>
                    <dt>H5: FAO meat index added to M0 ({levelText(h5.ci_level)} interval)</dt>
                    <dd>
                      {signed(h5.skill, 3)} ({signed(h5.ci[0], 3)} to {signed(h5.ci[1], 3)})
                    </dd>
                    <dd className="note">
                      Negative {h5.status}
                      {h5.note && ', narrowly'}. {h5.short_reading}
                    </dd>
                  </>
                )}
              </>
            )}
            <dt>Unchanged months, last {shown.quality.n_changes}</dt>
            <dd>{share(shown.quality.zero_change_share_36m)}</dd>
          </dl>
          <div className="foot-row">
            {how}
            {cardLink}
          </div>
        </>
      )}

      {expanded && (
        <>
          <p className="subtitle">
            {backtest && forecast
              ? `Backtest, ${backtest.n_test_months} months: the ${level} range held the price in ` +
                `${share(backtest.coverage80)}. Its mean width was ${backtest.mean_width_dlog.toFixed(3)} in ` +
                `log change; the ${meta.target_month} range is ` +
                `${(forecast.hi80_dlog - forecast.lo80_dlog).toFixed(3)} wide.`
              : `Unchanged months, last ${shown.quality.n_changes}: ${share(shown.quality.zero_change_share_36m)}.`}
          </p>
          <p className="scroll-hint">
            Scroll below for the national forecasts, scores and H1 to H5, then all {units.length} units.
          </p>
          {!forecast && <p className="disclosure">National median forecast. {meta.forecast_note}</p>}
          <div className="detail-lower">
            <div className="detail-box" tabIndex={0} role="region" aria-label="Evaluation tables">
              {national(file) && (
                <TargetTable
                  rows={[national(file)!, ...national(file)!.baselines]}
                  month={meta.target_month}
                  level={level}
                />
              )}
              <MethodTable evaluation={evaluation} level={level} />
              <HypothesisTable evaluation={evaluation} />
              {how}
            </div>
            <div className="detail-box" tabIndex={0} role="region" aria-label="Table of all units">
              <UnitTable units={units} shownId={shown.id} unit={unit} onSelect={onSelect} />
            </div>
          </div>
        </>
      )}
    </section>
  );
}

/** The national forecast, whatever is selected. */
const national = (file: ForecastFile) => file.series.find((s) => s.level === 'national')?.forecast ?? null;
