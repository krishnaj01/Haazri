import { ATTENDANCE_THRESHOLD } from '@/config/runtime';
import { useTheme } from '@/hooks/useTheme';

/**
 * Chart colours, validated (dataviz validate_palette.js) against the IIT Bhilai light (#ffffff) and
 * dark (#13161d) card surfaces. present/incomplete/absent are always shown with a legend, labels and a
 * table view (light amber is < 3:1 on white). Text never uses a series colour.
 */
const LIGHT = {
  present: '#2a78d6',
  incomplete: '#eda100',
  absent: '#d03b3b',
  series: '#2a78d6',
  series2: '#1baf7a', // second series beside blue (validated pair; light < 3:1 -> legend + table)
  ink: '#0b0b0b',
  inkSecondary: '#52514e',
  muted: '#6b6a65', // axis labels: >= 4.5:1 on white (was #898781, 3.6:1)
  grid: '#e1e0d9',
  axis: '#b5b4aa',
  surface: '#ffffff',
};

const DARK: typeof LIGHT = {
  present: '#3987e5',
  incomplete: '#c98500',
  absent: '#d03b3b',
  series: '#3987e5',
  series2: '#199e70',
  ink: '#f0efec',
  inkSecondary: '#c3c2b7',
  muted: '#a3a29b', // axis labels: ~7:1 on the dark card
  grid: '#30343f', // visible but recessive on the dark card (was #2c2c2a, ~1.1:1)
  axis: '#4a4f5c',
  surface: '#13161d',
};

export type ChartColors = typeof LIGHT;

/** Text drawn on top of a `#rrggbb` fill: near-black or white, whichever has more contrast (WCAG). */
export const inkOn = (fill: string): string => {
  const lin = (v: number) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  const [r, g, b] = [1, 3, 5].map((i) => lin(parseInt(fill.slice(i, i + 2), 16) / 255));
  const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return (lum + 0.05) / 0.05 > 1.05 / (lum + 0.05) ? '#0b0b0b' : '#ffffff';
};

export function useChartColors(): ChartColors {
  const dark = useTheme((s) => s.currentTheme.isDark);
  return dark ? DARK : LIGHT;
}

// From backend/config/haazri.yaml via GET /api/v1/config (see config/runtime.ts).
export { ATTENDANCE_THRESHOLD };

const FONT = 'Inter, system-ui, sans-serif';

/** Shared chrome: recessive hairline axes/grid, text tokens, themed tooltip. */
export function baseOption(c: ChartColors) {
  return {
    animationDuration: 400,
    textStyle: { fontFamily: FONT, color: c.inkSecondary },
    grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
    tooltip: {
      backgroundColor: c.surface,
      borderColor: c.grid,
      borderWidth: 1,
      padding: [8, 10],
      textStyle: { color: c.ink, fontFamily: FONT, fontSize: 12 },
      extraCssText: 'box-shadow: 0 4px 16px rgb(0 0 0 / 0.12); border-radius: 8px;',
    },
  };
}

export function valueAxis(c: ChartColors, extra: Record<string, unknown> = {}) {
  return {
    type: 'value',
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: c.muted, fontSize: 11 },
    splitLine: { lineStyle: { color: c.grid, width: 1, type: 'solid' } },
    ...extra,
  };
}

export function categoryAxis(c: ChartColors, data: string[], extra: Record<string, unknown> = {}) {
  return {
    type: 'category',
    data,
    axisLine: { lineStyle: { color: c.axis } },
    axisTick: { show: false },
    axisLabel: { color: c.muted, fontSize: 11 },
    ...extra,
  };
}

/** The required % (global, or a course's own) as a labelled reference line on a percentage axis. */
export function thresholdLine(c: ChartColors, axis: 'x' | 'y' = 'y', threshold: number = ATTENDANCE_THRESHOLD) {
  return {
    silent: true,
    symbol: 'none',
    lineStyle: { color: c.muted, type: 'dashed', width: 1 },
    label:
      axis === 'y'
        ? { formatter: `${threshold}% required`, color: c.muted, fontSize: 11, position: 'insideStartTop' }
        : { formatter: `${threshold}%`, color: c.muted, fontSize: 11, position: 'start' },
    data: [axis === 'y' ? { yAxis: threshold } : { xAxis: threshold }],
  };
}

export const pct = (v: number) => `${Number.isInteger(v) ? v : v.toFixed(1)}%`;
