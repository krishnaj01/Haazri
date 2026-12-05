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
  threshold?: number,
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
        markLine: thresholdLine(c, 'y', threshold),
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
    { key: 'incomplete' as const, name: 'Left early', color: c.incomplete },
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

/** How many had arrived N minutes in (cumulative), one or more series on a minutes axis. */
export function cumulativeLines(
  c: ChartColors,
  series: { name: string; color: string; minutes: number[] }[],
  total: number,
  xName: string,
  marks: { minute: number; label: string }[] = [],
): ChartOption {
  const max = Math.max(5, Math.ceil(Math.max(0, ...series.flatMap((s) => s.minutes))));
  const steps = (mins: number[]) => {
    const sorted = [...mins].sort((a, b) => a - b);
    const pts: [number, number][] = [[0, 0]];
    sorted.forEach((m, i) => pts.push([Math.round(m * 10) / 10, i + 1]));
    pts.push([max, sorted.length]);
    return pts;
  };
  return {
    ...baseOption(c),
    grid: { left: 8, right: 24, top: 24, bottom: 24, containLabel: true },
    tooltip: {
      ...baseOption(c).tooltip,
      trigger: 'axis',
      axisPointer: { type: 'line', lineStyle: { color: c.axis } },
      formatter: (ps: { seriesName: string; value: [number, number]; color: string }[]) =>
        `<b>${ps[0]?.value[0]} min</b><br/>${ps.map((p) => `${dot(p.color)}${p.seriesName}: ${p.value[1]} of ${total}`).join('<br/>')}`,
    },
    xAxis: valueAxis(c, { min: 0, max, name: xName, nameLocation: 'middle', nameGap: 24, nameTextStyle: { color: c.muted, fontSize: 11 }, splitLine: { show: false }, axisLine: { show: true, lineStyle: { color: c.axis } } }),
    yAxis: valueAxis(c, { min: 0, max: Math.max(1, total), minInterval: 1 }),
    series: series.map((s, i) => ({
      name: s.name,
      type: 'line',
      step: 'end',
      markLine:
        i === 0 && marks.length
          ? {
              silent: true,
              symbol: 'none',
              lineStyle: { color: c.muted, type: 'dashed', width: 1 },
              label: { color: c.muted, fontSize: 11, formatter: (p: { name: string }) => p.name, position: 'end', rotate: 0, align: 'left', padding: [0, 0, 0, 4] },
              data: marks.map((m) => ({ xAxis: m.minute, name: m.label })),
            }
          : undefined,
      showSymbol: false,
      data: steps(s.minutes),
      lineStyle: { width: 2, color: s.color },
      itemStyle: { color: s.color },
      areaStyle: series.length === 1 ? { color: s.color, opacity: 0.08 } : undefined,
    })),
  };
}

/** One subject vs a comparison (e.g. a student vs the class average) per category, both as %. */
export function compareBars(
  c: ChartColors,
  rows: { label: string; value: number; compare: number }[],
  names: [string, string],
): ChartOption {
  return {
    ...baseOption(c),
    tooltip: {
      ...baseOption(c).tooltip,
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: c.grid, opacity: 0.4 } },
      formatter: (ps: Params[]) => {
        const r = rows[ps[0].dataIndex];
        return `<b>${r.label}</b><br/>${dot(c.series)}${names[0]}: ${pct(r.value)}<br/>${dot(c.muted)}${names[1]}: ${pct(r.compare)}`;
      },
    },
    xAxis: categoryAxis(c, rows.map((r) => r.label)),
    yAxis: valueAxis(c, { min: 0, max: 100, interval: 25, axisLabel: { color: c.muted, fontSize: 11, formatter: '{value}%' } }),
    series: [
      {
        name: names[0],
        type: 'bar',
        barMaxWidth: BAR,
        barGap: '15%',
        data: rows.map((r) => r.value),
        itemStyle: { color: c.series, borderRadius: [4, 4, 0, 0] },
        label: { show: true, position: 'top', color: c.inkSecondary, fontSize: 11, formatter: (p: Params) => pct(Number(p.value)) },
        markLine: thresholdLine(c, 'y'),
      },
      {
        name: names[1],
        type: 'bar',
        barMaxWidth: BAR,
        data: rows.map((r) => r.compare),
        itemStyle: { color: c.muted, opacity: 0.55, borderRadius: [4, 4, 0, 0] },
      },
    ],
  };
}
