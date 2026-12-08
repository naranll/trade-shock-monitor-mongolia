/** The only place that talks to ECharts: make a chart in a div, give it options, resize, report clicks, remove. */
import { useEffect, useRef, useState } from 'react';
import * as echarts from 'echarts/core';
import { LineChart, LinesChart, ScatterChart } from 'echarts/charts';
import { GeoComponent, GridComponent, TooltipComponent } from 'echarts/components';
import { SVGRenderer } from 'echarts/renderers';
import type { EChartsCoreOption } from 'echarts/core';

echarts.use([LineChart, LinesChart, ScatterChart, GeoComponent, GridComponent, TooltipComponent, SVGRenderer]);

export { echarts };

/** What was clicked: a map region or a data item. `null` means empty space inside the chart. */
export interface ChartClick {
  componentType: string;
  name: string;
  data?: unknown;
}

interface Props {
  /** Built from the chart's size, so labels can adapt to narrow screens. */
  option: (width: number, height: number) => EChartsCoreOption;
  /** What a screen reader hears instead of the picture. */
  label: string;
  className?: string;
  onClick?: (hit: ChartClick | null) => void;
}

/** A panel that is animating changes size every frame; redraw once it has settled. */
const SETTLE_MS = 60;

export function EChart({ option, label, className, onClick }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const click = useRef(onClick);
  click.current = onClick;
  const [size, setSize] = useState({ width: 0, height: 0 });

  useEffect(() => {
    const element = host.current!;
    const made = echarts.init(element, undefined, { renderer: 'svg' });
    chart.current = made;
    made.on('click', (hit) => click.current?.(hit as unknown as ChartClick));
    made.getZr().on('click', (event) => {
      if (!event.target) click.current?.(null);
    });
    let timer = 0;
    const observer = new ResizeObserver(() => {
      // a box with no width or height (while the layout changes) breaks the map's projection: wait for the next size
      if (!element.clientWidth || !element.clientHeight) return;
      made.resize();
      window.clearTimeout(timer);
      timer = window.setTimeout(
        () => setSize({ width: element.clientWidth, height: element.clientHeight }),
        SETTLE_MS,
      );
    });
    observer.observe(element);
    return () => {
      window.clearTimeout(timer);
      observer.disconnect();
      made.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    if (size.width && size.height) {
      chart.current?.setOption({ animation: false, ...option(size.width, size.height) }, true);
    }
  }, [option, size]);

  return <div ref={host} className={className ? `chart ${className}` : 'chart'} role="img" aria-label={label} />;
}
