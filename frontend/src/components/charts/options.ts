// ECharts option builders shared by the dashboards (mark specs: 2px lines, >=8px dots with a surface
// ring, bars <= 24px with 4px rounded data ends, a 2px surface gap between stacked segments).
import type { ChartOption } from '@/components/charts/echarts';
import { ATTENDANCE_THRESHOLD, baseOption, categoryAxis, pct, thresholdLine, valueAxis, type ChartColors } from '@/components/charts/theme';

const BAR = 24;

const dateLabel = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
export const weekLabel = (iso: string) => `Week of ${dateLabel(iso)}`;
export { dateLabel };

type Params = { dataIndex: number; value: number | null; seriesName: string; name: string; color: string };
const dot = (color: string) => `<span style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${color};margin-right:6px"></span>`;

/** % per period as a line, gaps where nothing was held, with the 75% requirement. */
export function percentTrend(
  c: ChartColors,
  points: { label: string; value: number | null; detail: string }[],
  name: string,
): ChartOption {
  return {
    ...baseOption(c),
    grid: { left: 8, right: 24, top: 24, bottom: 8, containLabel: true },
    tooltip: {
      ...baseOption(c).tooltip,
      trigger: 'axis',
      axisPointer: { type: 'line', lineStyle: { color: c.axis } },
      formatter: (ps: Params[]) => {
        const p = points[ps[0].dataIndex];
        return `<b>${p.label}</b><br/>${p.value == null ? 'No lectures held' : `${dot(c.series)}${pct(p.value)} · ${p.detail}`}`;
      },
    },
    xAxis: categoryAxis(c, points.map((p) => p.label), { boundaryGap: false }),
    yAxis: valueAxis(c, { min: 0, max: 100, interval: 25, axisLabel: { color: c.muted, fontSize: 11, formatter: '{value}%' } }),
    series: [
      {
        name,
        type: 'line',
        data: points.map((p) => p.value),
        connectNulls: false,
        lineStyle: { width: 2, color: c.series, cap: 'round', join: 'round' },
        itemStyle: { color: c.series, borderColor: c.surface, borderWidth: 2 },
        symbol: 'circle',
        symbolSize: 9,
        areaStyle: { color: c.series, opacity: 0.08 },
        markLine: thresholdLine(c, 'y'),
      },
    ],
  };
}

/** Ranked horizontal bars of a % (largest first), 75% line, below-threshold bars in the alert colour. */
export function rankedPercentBars(c: ChartColors, rows: { label: string; value: number; detail: string }[], name: string): ChartOption {
  const sorted = [...rows].sort((a, b) => b.value - a.value);
  return {
    ...baseOption(c),
    grid: { left: 8, right: 40, top: 20, bottom: 8, containLabel: true },
    tooltip: {
      ...baseOption(c).tooltip,
      trigger: 'item',
      formatter: (p: Params) => {
        const r = sorted[p.dataIndex];
        return `<b>${r.label}</b><br/>${dot(p.color)}${pct(r.value)} · ${r.detail}`;
      },
    },
    xAxis: valueAxis(c, { min: 0, max: 100, interval: 25, axisLabel: { color: c.muted, fontSize: 11, formatter: '{value}%' } }),
    yAxis: categoryAxis(c, sorted.map((r) => r.label), { inverse: true, axisLabel: { color: c.inkSecondary, fontSize: 12 } }),
    series: [
      {
        name,
        type: 'bar',
        barMaxWidth: BAR,
        data: sorted.map((r) => ({ value: r.value, itemStyle: { color: r.value >= ATTENDANCE_THRESHOLD ? c.series : c.absent } })),
        itemStyle: { borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: 'right', color: c.inkSecondary, fontSize: 11, formatter: (p: Params) => pct(Number(p.value)) },
        markLine: thresholdLine(c, 'x'),
      },
    ],
  };
}

/** Stacked present / incomplete / absent per lecture. */
export function outcomeColumns(
  c: ChartColors,
  rows: { label: string; present: number; incomplete: number; absent: number }[],
): ChartOption {
  const parts = [
    { key: 'present' as const, name: 'Present', color: c.present },
    { key: 'incomplete' as const, name: 'Incomplete', color: c.incomplete },
    { key: 'absent' as const, name: 'Absent', color: c.absent },
  ];
  return {
    ...baseOption(c),
    tooltip: {
      ...baseOption(c).tooltip,
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: c.grid, opacity: 0.4 } },
      formatter: (ps: Params[]) => {
        const r = rows[ps[0].dataIndex];
        const total = r.present + r.incomplete + r.absent;
        return `<b>${r.label}</b><br/>${parts.map((p) => `${dot(p.color)}${p.name}: ${r[p.key]}`).join('<br/>')}<br/><span style="color:${c.muted}">${total ? pct(Math.round((1000 * r.present) / total) / 10) : '—'} present</span>`;
      },
    },
    xAxis: categoryAxis(c, rows.map((r) => r.label)),
    yAxis: valueAxis(c, { minInterval: 1 }),
    series: parts.map((p, i) => ({
      name: p.name,
      type: 'bar',
      stack: 'outcome',
      barMaxWidth: BAR,
      data: rows.map((r) => r[p.key]),
      itemStyle: { color: p.color, borderColor: c.surface, borderWidth: 1, borderRadius: i === parts.length - 1 ? [4, 4, 0, 0] : 0 },
      emphasis: { focus: 'series' },
    })),
  };
}

/** Single-series columns of counts (lectures per day, check-in delay histogram). */
export function countColumns(c: ChartColors, rows: { label: string; value: number; detail?: string }[], name: string, unit: string): ChartOption {
  return {
    ...baseOption(c),
    tooltip: {
      ...baseOption(c).tooltip,
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: c.grid, opacity: 0.4 } },
      formatter: (ps: Params[]) => {
        const r = rows[ps[0].dataIndex];
        return `<b>${r.detail ?? r.label}</b><br/>${dot(c.series)}${r.value} ${unit}`;
      },
    },
    xAxis: categoryAxis(c, rows.map((r) => r.label), { axisLabel: { color: c.muted, fontSize: 11, hideOverlap: true } }),
    yAxis: valueAxis(c, { minInterval: 1 }),
    series: [
      {
        name,
        type: 'bar',
        barMaxWidth: BAR,
        data: rows.map((r) => r.value),
        itemStyle: { color: c.series, borderRadius: [4, 4, 0, 0] },
      },
    ],
  };
}

/** Ranked horizontal count bars (e.g. rejected scans by reason), largest first. */
export function rankedCountBars(c: ChartColors, rows: { label: string; value: number }[], name: string): ChartOption {
  const sorted = [...rows].sort((a, b) => b.value - a.value);
  return {
    ...baseOption(c),
    grid: { left: 8, right: 32, top: 8, bottom: 8, containLabel: true },
    tooltip: { ...baseOption(c).tooltip, trigger: 'item', formatter: (p: Params) => `<b>${p.name}</b><br/>${dot(c.series)}${p.value}` },
    xAxis: valueAxis(c, { minInterval: 1 }),
    yAxis: categoryAxis(c, sorted.map((r) => r.label), { inverse: true, axisLabel: { color: c.inkSecondary, fontSize: 12, width: 160, overflow: 'truncate' } }),
    series: [
      {
        name,
        type: 'bar',
        barMaxWidth: BAR,
        data: sorted.map((r) => r.value),
        itemStyle: { color: c.series, borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: 'right', color: c.inkSecondary, fontSize: 11 },
      },
    ],
  };
}
