/** The only place that talks to ECharts: make a chart in a div, give it options, resize and remove it. */
import { useEffect, useRef, useState } from 'react';
import * as echarts from 'echarts/core';
import { LineChart, LinesChart, ScatterChart } from 'echarts/charts';
import { GeoComponent, GridComponent, TooltipComponent } from 'echarts/components';
import { SVGRenderer } from 'echarts/renderers';
import type { EChartsCoreOption } from 'echarts/core';

echarts.use([LineChart, LinesChart, ScatterChart, GeoComponent, GridComponent, TooltipComponent, SVGRenderer]);

export { echarts };

interface Props {
  /** Built from the chart's size, so labels can adapt to narrow screens. */
  option: (width: number, height: number) => EChartsCoreOption;
  /** What a screen reader hears instead of the picture. */
  label: string;
  className?: string;
}

export function EChart({ option, label, className }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });

  useEffect(() => {
    const element = host.current!;
    chart.current = echarts.init(element, undefined, { renderer: 'svg' });
    const observer = new ResizeObserver(() => {
      chart.current?.resize();
      setSize({ width: element.clientWidth, height: element.clientHeight });
    });
    observer.observe(element);
    return () => {
      observer.disconnect();
      chart.current?.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    if (size.width && size.height) chart.current?.setOption(option(size.width, size.height), true);
  }, [option, size]);

  return <div ref={host} className={className ? `chart ${className}` : 'chart'} role="img" aria-label={label} />;
}
