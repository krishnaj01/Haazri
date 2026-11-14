import React, { useEffect, useRef } from 'react';

import { echarts, type ChartOption } from '@/components/charts/echarts';

interface EChartProps {
  option: ChartOption;
  /** Accessible summary of what the chart shows. */
  label: string;
  height?: number;
  className?: string;
}

/** One ECharts canvas: created once, re-optioned on change, resized with its container. */
export const EChart: React.FC<EChartProps> = ({ option, label, height = 260, className = '' }) => {
  const el = useRef<HTMLDivElement>(null);
  const chart = useRef<ReturnType<typeof echarts.init> | null>(null);

  useEffect(() => {
    if (!el.current) return;
    const instance = echarts.init(el.current, undefined, { renderer: 'canvas' });
    chart.current = instance;
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(el.current);
    return () => {
      observer.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    chart.current?.setOption(option, { notMerge: true });
  }, [option]);

  return <div ref={el} role="img" aria-label={label} className={`w-full ${className}`} style={{ height }} />;
};
