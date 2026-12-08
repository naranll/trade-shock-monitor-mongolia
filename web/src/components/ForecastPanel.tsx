/** Right panel: national forecast with its interval, then how well the method has done. */
import { useCallback } from 'react';
import { EChart } from './EChart';
import { color, type as font } from '../theme/tokens';
import { CHART_MONTHS, CLOSEUP_MONTHS, CLOSEUP_SHARE } from '../theme/layout';
import { methodName, price, share, signed, unitText } from '../data/format';
import type { ForecastFile, Series } from '../data/types';

interface Props {
  file: ForecastFile;
  national: Series;
}

export function ForecastPanel({ file, national }: Props) {
  const { metadata: meta, evaluation } = file;
  const history = national.history.slice(-CHART_MONTHS);
  const forecast = national.forecast;
  const level = share(meta.method.interval_level);
  const unit = unitText(meta.good.unit);

  const option = useCallback(
    (width: number) => {
      const months = history.map((h) => h.month);
      const near = history.slice(-CLOSEUP_MONTHS);
      const nearMonths = [...near.map((h) => h.month), forecast.month];
      const last = history[history.length - 1].price_mnt;
      // from the last actual price to the forecast month; empty before that
      const fromLast = (end: number) =>
        nearMonths.map((_, i) => (i === near.length - 1 ? last : i === near.length ? end : null));
      const low = fromLast(forecast.lo80);
      const bandHeight = fromLast(forecast.hi80).map((high, i) => (high === null ? null : high - (low[i] as number)));
      // the month before the first one shown is needed to know whether the first one repeats it
      const offset = national.history.length - history.length;
      const unchanged = history.map((h, i) =>
        offset + i > 0 && national.history[offset + i - 1].price_mnt === h.price_mnt ? h.price_mnt : null,
      );
      // both parts use one price scale, so heights can be compared across them
      const values = [...history.map((h) => h.price_mnt), forecast.lo80, forecast.hi80];
      const yMin = Math.floor(Math.min(...values) / 500) * 500;
      const yMax = Math.ceil(Math.max(...values) / 500) * 500;

      const axisText = { color: color.textSecondary, fontFamily: font.family, fontSize: font.small };
      const closeupWidth = Math.round(width * CLOSEUP_SHARE);
      const monthAxis = (gridIndex: number, data: string[]) => ({
        type: 'category',
        gridIndex,
        data,
        boundaryGap: false,
        axisLabel: {
          ...axisText,
          interval: (i: number) => i === 0 || i === data.length - 1,
          showMinLabel: true,
          showMaxLabel: true,
          alignMinLabel: 'left',
          alignMaxLabel: 'right',
        },
        axisLine: { lineStyle: { color: color.borderStrong } },
        axisTick: { show: false },
      });
      const priceAxis = (gridIndex: number, name: string) => ({
        type: 'value',
        gridIndex,
        min: yMin,
        max: yMax,
        name,
        nameTextStyle: { ...axisText, align: 'left' },
        nameGap: 10,
        axisLabel: { ...axisText, show: gridIndex === 0, formatter: (v: number) => price(v) },
        splitLine: { lineStyle: { color: color.border } },
      });
      const closeup = { type: 'line', xAxisIndex: 1, yAxisIndex: 1 };
      const bandEdge = { color: color.forecast, width: 1 };

      return {
        grid: [
          { left: 48, right: closeupWidth + 10, top: 28, bottom: 22 },
          { left: width - closeupWidth, right: 8, top: 28, bottom: 22, show: true, backgroundColor: color.raised, borderWidth: 0 },
        ],
        tooltip: {
          trigger: 'axis',
          backgroundColor: color.raised,
          borderColor: color.borderStrong,
          textStyle: { color: color.textPrimary, fontFamily: font.family, fontSize: font.body },
          axisPointer: { type: 'line', lineStyle: { color: color.textMuted } },
          formatter: (items: { axisValue: string }[]) => {
            const month = items[0].axisValue;
            const box = document.createElement('div');
            const add = (tag: string, text: string) => {
              box.appendChild(document.createElement(tag)).textContent = text;
            };
            add('strong', month);
            const i = months.indexOf(month);
            if (i >= 0) {
              add('div', `${price(history[i].price_mnt)} ${unit}, actual`);
              if (unchanged[i] !== null) add('div', '= unchanged from the month before; may be carried forward');
            } else {
              add('div', `${price(forecast.price_mnt)} ${unit}, forecast`);
              add('div', `${level} interval ${price(forecast.lo80)} to ${price(forecast.hi80)}`);
            }
            return box;
          },
        },
        xAxis: [monthAxis(0, months), monthAxis(1, nearMonths)],
        yAxis: [priceAxis(0, unit), priceAxis(1, 'Close-up')],
        series: [
          {
            type: 'line',
            data: history.map((h) => h.price_mnt),
            symbol: 'none',
            lineStyle: { color: color.actual, width: 2 },
          },
          {
            type: 'scatter',
            data: unchanged,
            symbol: 'circle',
            symbolSize: 8,
            itemStyle: { color: color.panel, borderColor: color.actual, borderWidth: 1.5 },
          },
          { ...closeup, data: low, stack: 'band', symbol: 'none', silent: true, lineStyle: bandEdge },
          {
            ...closeup,
            data: bandHeight,
            stack: 'band',
            symbol: 'none',
            silent: true,
            lineStyle: bandEdge,
            areaStyle: { color: color.forecast, opacity: 0.3 },
          },
          {
            ...closeup,
            data: [...near.map((h) => h.price_mnt), null],
            symbol: 'none',
            lineStyle: { color: color.actual, width: 2 },
          },
          {
            ...closeup,
            showAllSymbol: true,
            z: 5,
            data: fromLast(forecast.price_mnt),
            symbol: 'diamond',
            symbolSize: (_: unknown, p: { dataIndex: number }) => (p.dataIndex === near.length ? 12 : 0),
            itemStyle: { color: color.forecast },
            lineStyle: { color: color.forecast, width: 2, type: 'dashed' },
          },
        ],
      };
    },
    [history, forecast, national, level, unit],
  );

  const m0 = evaluation.methods.find((m) => m.name === 'M0');
  const m0Reading = !m0?.ci95 ? '' : m0.ci95[0] > 0 ? 'above zero' : m0.ci95[1] < 0 ? 'below zero' : 'includes zero';

  return (
    <section className="panel area-right" aria-labelledby="forecast-title">
      <h2 id="forecast-title">National forecast for {meta.target_month}</h2>
      <p className="subtitle">
        {methodName(meta.method.name)}, {meta.label}, {meta.horizon_months} month ahead
      </p>
      <p className="subtitle">{meta.method.why_chosen}</p>
      <p className="headline">
        <span className="key key-forecast" aria-hidden="true" />
        <strong>{price(forecast.price_mnt)}</strong> {unit}
        <span className="range">
          {level} interval {price(forecast.lo80)} to {price(forecast.hi80)}
        </span>
      </p>
      <EChart
        option={option}
        className="forecast-chart"
        label={
          `Line chart, national median price in ${unit}, ${history[0].month} to ${meta.forecast_origin}, ` +
          `with a close-up of the forecast for ${forecast.month}. ` +
          `Last actual ${price(history[history.length - 1].price_mnt)}. Forecast ${price(forecast.price_mnt)}, ` +
          `${level} interval ${price(forecast.lo80)} to ${price(forecast.hi80)}.`
        }
      />
      <ul className="legend">
        <li>
          <span className="line-key line-actual" aria-hidden="true" />
          Actual, last {history.length} months
        </li>
        <li>
          <span className="line-key line-forecast" aria-hidden="true" />
          Forecast (dashed, ◆)
        </li>
        <li>
          <span className="band-key" aria-hidden="true" />
          {level} interval
        </li>
        <li>
          <span className="dot-key" aria-hidden="true" />
          Unchanged, may be carried forward
        </li>
      </ul>

      <h3>How well it has done (skill above 0 is better)</h3>
      <dl className="evaluation">
        <dt>Test months</dt>
        <dd>{national.backtest.n_test_months}</dd>
        <dt>{level} intervals that held the price</dt>
        <dd>{share(national.backtest.coverage80)}</dd>
        <dt>Mean interval width</dt>
        <dd>
          {price(national.backtest.mean_width_mnt)} {unit}
        </dd>
        <dt>Skill against last value</dt>
        <dd>{signed(national.backtest.skill_vs_last_value, 2)}</dd>
        {m0?.ci95 && m0.skill_vs_best_baseline !== null && (
          <>
            <dt>{methodName(m0.name)} skill against best baseline</dt>
            <dd>{signed(m0.skill_vs_best_baseline, 2)}</dd>
            <dd className="note">
              95% interval {signed(m0.ci95[0], 2)} to {signed(m0.ci95[1], 2)}: {m0Reading}
            </dd>
          </>
        )}
        <dt>Unchanged months, last {national.quality.n_changes}</dt>
        <dd>{share(national.quality.zero_change_share_36m)}</dd>
      </dl>

      <details className="how">
        <summary>How this was made</summary>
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
    </section>
  );
}
