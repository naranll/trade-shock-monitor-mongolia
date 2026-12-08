/**
 * The price chart of the right panel: history on the left, a close-up of the forecast on the right, one price scale.
 * With `predictions` the history part also shows the backtest. Lines and bands are labelled on the chart.
 */
import { color, type as font } from '../theme/tokens';
import { CLOSEUP_BOTH_MONTHS, CLOSEUP_MONTHS, NARROW_CHART } from '../theme/layout';
import { price } from '../data/format';
import type { Prediction, Series } from '../data/types';

interface Input {
  series: Series;
  /** How many months of history to draw. */
  months: number;
  predictions?: Prediction[];
  /** Share of the width given to the close-up. */
  closeupShare: number;
  unit: string;
  level: string;
}

export function forecastOption({ series, months, predictions, closeupShare, unit, level }: Input) {
  return (width: number) => {
    const history = series.history.slice(-months);
    const labels = history.map((h) => h.month);
    const forecast = series.forecast;
    const near = history.slice(-CLOSEUP_MONTHS);
    const nearMonths = [...near.map((h) => h.month), forecast.month];
    const last = history[history.length - 1].price_mnt;
    // from the last actual price to the forecast month; empty before that
    const fromLast = (end: number) =>
      nearMonths.map((_, i) => (i === near.length - 1 ? last : i === near.length ? end : null));
    const low = fromLast(forecast.lo80);
    const bandHeight = fromLast(forecast.hi80).map((high, i) => (high === null ? null : high - (low[i] as number)));
    // the month before the first one shown is needed to know whether the first one repeats it
    const offset = series.history.length - history.length;
    const unchanged = history.map((h, i) =>
      offset + i > 0 && series.history[offset + i - 1].price_mnt === h.price_mnt ? h.price_mnt : null,
    );
    const byMonth = new Map((predictions ?? []).map((p) => [p.month, p]));
    const backtest = labels.map((m) => byMonth.get(m) ?? null);

    // both parts use one price scale, so heights can be compared across them
    const values = [
      ...history.map((h) => h.price_mnt),
      forecast.lo80,
      forecast.hi80,
      ...backtest.flatMap((p) => (p ? [p.lo80, p.hi80] : [])),
    ];
    // about four round steps, so the first and last tick labels never crowd their neighbours
    const span = Math.max(...values) - Math.min(...values);
    const step = [250, 500, 1000, 2000, 2500, 5000].find((s) => span / s <= 4) ?? 10000;
    const yMin = Math.floor(Math.min(...values) / step) * step;
    // headroom for the labels above the lines
    const yMax = Math.ceil((Math.max(...values) * 1.08) / step) * step;

    /** index of the highest or lowest value between two shares of the window: a free spot for a label */
    const extreme = (series_: (number | null)[], from: number, to: number, sign: 1 | -1) => {
      let best = -1;
      for (let i = Math.floor(series_.length * from); i < series_.length * to; i++) {
        const v = series_[i];
        if (v !== null && (best < 0 || sign * v > sign * (series_[best] as number))) best = i;
      }
      return best;
    };
    const textStyle = {
      color: color.textPrimary,
      fontFamily: font.family,
      fontSize: font.small,
      textBorderColor: color.panel,
      textBorderWidth: 3,
    };
    // prices drift upwards, so a label above runs leftwards and a label below runs rightwards, away from the line
    const lineName = (data: (number | null)[], at: number, text: string, mark: string, below = false) => ({
      type: 'scatter',
      silent: true,
      z: 8,
      symbol: 'circle',
      symbolSize: 7,
      itemStyle: { color: mark },
      data: data.map((v, i) => (i === at ? v : null)),
      label: { show: true, position: below ? 'bottom' : 'top', align: below ? 'left' : 'right', formatter: text, ...textStyle },
    });

    const axisText = { color: color.textSecondary, fontFamily: font.family, fontSize: font.small };
    const closeupWidth = Math.round(width * closeupShare);
    // the last month is always labelled; in a narrow close-up the first would push it off, so it goes
    const monthAxis = (gridIndex: number, data: string[], first = true) => ({
      type: 'category',
      gridIndex,
      data,
      boundaryGap: false,
      axisLabel: {
        ...axisText,
        interval: (i: number) => (first && i === 0) || i === data.length - 1,
        showMinLabel: first,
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
      interval: step,
      name,
      nameTextStyle: { ...axisText, align: 'left' },
      nameGap: 10,
      axisLabel: { ...axisText, show: gridIndex === 0, formatter: (v: number) => price(v) },
      splitLine: { lineStyle: { color: color.border } },
    });
    const closeup = { type: 'line', xAxisIndex: 1, yAxisIndex: 1 };
    const bandEdge = { color: color.forecast, width: 1 };
    const actual = history.map((h) => h.price_mnt);

    // thin edges, so the range can be seen as well as its faint fill
    const rangeEdge = { color: color.forecast, width: 1, opacity: 0.6 };
    const backtestSeries = predictions
      ? [
          {
            type: 'line',
            data: backtest.map((p) => p?.lo80 ?? null),
            stack: 'backtest',
            symbol: 'none',
            silent: true,
            lineStyle: rangeEdge,
          },
          {
            type: 'line',
            data: backtest.map((p) => (p ? p.hi80 - p.lo80 : null)),
            stack: 'backtest',
            symbol: 'none',
            silent: true,
            lineStyle: rangeEdge,
            areaStyle: { color: color.forecast, opacity: 0.25 },
          },
          {
            type: 'line',
            data: backtest.map((p) => p?.price_mnt ?? null),
            symbol: 'none',
            lineStyle: { color: color.forecast, width: 1.5 },
          },
        ]
      : [];

    const names = [lineName(actual, extreme(actual, 0.2, 0.55, 1), 'Actual', color.actual)];
    if (predictions) {
      const lows = backtest.map((p) => p?.lo80 ?? null);
      const narrow = width < NARROW_CHART;
      const text = narrow ? `Backtest, ${level} range` : `Backtest prediction, shaded ${level} range`;
      const at = extreme(lows, narrow ? 0.3 : 0.45, narrow ? 0.45 : 0.65, -1);
      names.push(lineName(lows, at, text, color.forecast, true));
    }

    return {
      grid: [
        { left: 48, right: closeupWidth + 10, top: 28, bottom: 22 },
        {
          left: width - closeupWidth,
          right: 8,
          top: 28,
          bottom: 22,
          show: true,
          backgroundColor: color.raised,
          borderWidth: 0,
        },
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
          const i = labels.indexOf(month);
          if (i >= 0) {
            add('div', `${price(history[i].price_mnt)} ${unit}, actual`);
            const p = backtest[i];
            if (p) {
              add('div', `${price(p.price_mnt)} ${unit}, backtest prediction`);
              add('div', `${level} range ${price(p.lo80)} to ${price(p.hi80)}`);
            }
            if (unchanged[i] !== null) add('div', '= unchanged from the month before; may be carried forward');
          } else {
            add('div', `${price(forecast.price_mnt)} ${unit}, forecast`);
            add('div', `${level} range ${price(forecast.lo80)} to ${price(forecast.hi80)}`);
          }
          return box;
        },
      },
      xAxis: [monthAxis(0, labels), monthAxis(1, nearMonths, closeupWidth >= CLOSEUP_BOTH_MONTHS)],
      yAxis: [priceAxis(0, unit), priceAxis(1, 'Close-up')],
      series: [
        ...backtestSeries,
        {
          type: 'line',
          data: actual,
          symbol: 'none',
          z: 3,
          lineStyle: { color: color.actual, width: 2 },
        },
        {
          type: 'scatter',
          data: unchanged,
          symbol: 'circle',
          symbolSize: predictions ? 6 : 8,
          z: 4,
          itemStyle: { color: color.panel, borderColor: color.actual, borderWidth: 1.5 },
        },
        ...names,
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
        {
          // the name of the dashed line and its band, just above the top of the band
          type: 'scatter',
          xAxisIndex: 1,
          yAxisIndex: 1,
          silent: true,
          symbolSize: 0,
          data: nearMonths.map((_, i) => (i === near.length ? forecast.hi80 : null)),
          label: {
            show: true,
            position: 'top',
            align: 'right',
            offset: [6, 0],
            formatter: `Forecast ◆\nshaded ${level} range`,
            lineHeight: 15,
            ...textStyle,
          },
        },
      ],
    };
  };
}
