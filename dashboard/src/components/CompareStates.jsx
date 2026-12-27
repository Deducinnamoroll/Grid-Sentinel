import { useMemo, useState } from 'react'
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts'
import { SectionCard, ChartBox, Pills, Select, ChartTooltip, Empty } from './ui'
import { AXIS, GRID, LEGEND, DATE_AXIS } from '../lib/chart'
import { zipColumns } from '../lib/data'
import { fmtMonth, fmtMW, fmtNum } from '../lib/format'

// Two states side by side: a head-to-head of their last 365 days, then their
// monthly histories on one chart, as actual values or indexed to 2019 so a
// small state's growth can be read against a large one's.

const A = '#38bdf8'
const B = '#fbbf24'

const METRICS = [
  {
    id: 'peak',
    label: 'Peak demand',
    unit: 'MW',
    fmt: (v) => fmtMW(v),
    tick: (v) => (v >= 1000 ? Math.round(v / 1000) + 'k' : v),
  },
  {
    id: 'energy',
    label: 'Energy met',
    unit: 'MU/day',
    fmt: (v) => fmtNum(v, 1) + ' MU/day',
    tick: (v) => v,
  },
  {
    id: 'shortage',
    label: 'Shortage',
    unit: 'MU/day',
    fmt: (v) => fmtNum(v, 2) + ' MU/day',
    tick: (v) => v,
  },
]
const MODES = [
  { id: 'actual', label: 'Actual' },
  { id: 'index', label: 'Indexed, 2019 = 100' },
]

// Rows of the head-to-head. Bars grow outward from the centre line, each row
// scaled to the larger of the two values.
const ROWS = [
  { key: 'energyMu', label: 'Energy, last 365 days', fmt: (v) => fmtNum(v) + ' MU' },
  { key: 'share', label: 'Share of all states', fmt: (v) => fmtNum(v, 1) + '%' },
  { key: 'peakMw', label: 'Peak demand, last 365 days', fmt: (v) => fmtMW(v) },
  {
    key: 'growthPct',
    label: 'Energy growth vs prior year',
    fmt: (v) => (v >= 0 ? '+' : '') + fmtNum(v, 1) + '%',
    signed: true,
  },
  { key: 'shortageDays', label: 'Days with any shortage', fmt: (v) => fmtNum(v), bad: true },
]

function Bar({ value, max, side, color }) {
  const w = value === null || value === undefined || !max ? 0 : (Math.abs(value) / max) * 100
  return (
    <div className={`flex h-2 ${side === 'left' ? 'justify-end' : ''}`}>
      <div
        className="h-full rounded-full"
        style={{ width: `${w}%`, background: color, opacity: value < 0 ? 0.45 : 1 }}
      />
    </div>
  )
}

function HeadToHead({ a, b }) {
  return (
    <div className="rounded-2xl border border-white/8 bg-black/20 p-4 sm:p-5">
      <div className="mb-4 grid grid-cols-2 gap-4 text-sm font-semibold">
        <div className="truncate text-right" style={{ color: A }}>
          {a.name}
        </div>
        <div className="truncate" style={{ color: B }}>
          {b.name}
        </div>
      </div>
      <div className="space-y-4">
        {ROWS.map((r) => {
          const va = a[r.key]
          const vb = b[r.key]
          const max = Math.max(Math.abs(va ?? 0), Math.abs(vb ?? 0))
          const winner =
            va === null || vb === null || va === vb ? null : (r.bad ? va < vb : va > vb) ? 'a' : 'b'
          return (
            <div key={r.key}>
              <div className="mb-1.5 text-center text-[11px] text-slate-500">{r.label}</div>
              <div className="grid grid-cols-2 items-center gap-x-4 gap-y-1">
                <div
                  className={`text-right text-sm tabular-nums ${winner === 'a' ? 'font-semibold text-slate-50' : 'text-slate-400'}`}
                >
                  {va === null || va === undefined ? 'N/A' : r.fmt(va)}
                </div>
                <div
                  className={`text-sm tabular-nums ${winner === 'b' ? 'font-semibold text-slate-50' : 'text-slate-400'}`}
                >
                  {vb === null || vb === undefined ? 'N/A' : r.fmt(vb)}
                </div>
                <Bar value={va} max={max} side="left" color={A} />
                <Bar value={vb} max={max} side="right" color={B} />
              </div>
            </div>
          )
        })}
      </div>
      <p className="mt-5 text-[11px] leading-relaxed text-slate-600">
        Bold marks the larger figure (the smaller, for shortage days). Growth is shown only where
        both years are complete; a paler bar is a fall.
      </p>
    </div>
  )
}

export default function CompareStates({ data }) {
  const states = useMemo(() => data.entities.filter((e) => e.isState), [data.entities])
  const options = useMemo(
    () =>
      [...states]
        .map((e) => e.name)
        .sort()
        .map((n) => ({ value: n, label: n })),
    [states],
  )
  const [nameA, setNameA] = useState(states[0]?.name || '')
  const [nameB, setNameB] = useState(states[2]?.name || states[1]?.name || '')
  const [metricId, setMetricId] = useState('energy')
  const [mode, setMode] = useState('index')
  const metric = METRICS.find((m) => m.id === metricId)

  const total = useMemo(() => states.reduce((s, e) => s + (e.energyMu || 0), 0), [states])
  const pick = (name) => {
    const e = states.find((x) => x.name === name)
    return e ? { ...e, share: total ? (e.energyMu / total) * 100 : null } : null
  }
  const a = pick(nameA)
  const b = pick(nameB)

  const rows = useMemo(() => {
    const series = (name) =>
      data.history[name] ? zipColumns(data.history[name]).map((r) => r[metricId]) : []
    const sa = series(nameA)
    const sb = series(nameB)
    // Index base: the average of each state's 2019 months.
    const base = (s) => {
      const v = data.months
        .map((m, i) => (m.startsWith('2019') ? s[i] : null))
        .filter((x) => x !== null && x !== undefined)
      return v.length ? v.reduce((p, c) => p + c, 0) / v.length : null
    }
    const ba = base(sa)
    const bb = base(sb)
    const conv = (v, bs) =>
      v === null || v === undefined ? null : mode === 'index' ? (bs ? (v / bs) * 100 : null) : v
    const out = data.months.map((m, i) => ({
      month: fmtMonth(m),
      [nameA]: conv(sa[i], ba),
      [nameB]: conv(sb[i], bb),
    }))
    const first = out.findIndex((r) => r[nameA] !== null || r[nameB] !== null)
    return first > 0 ? out.slice(first) : out
  }, [data, nameA, nameB, metricId, mode])

  // Indexing shortage to 2019 is meaningless when 2019 had none.
  const indexable = metricId !== 'shortage'
  const effMode = indexable ? mode : 'actual'
  const fmt = effMode === 'index' ? (v) => fmtNum(v, 0) : metric.fmt
  const lastMonth = data.months[data.months.length - 1]

  if (!a || !b) return null
  return (
    <SectionCard
      title="Compare two states"
      subtitle={`Head to head over the 365 days to ${data.asOf}, then month by month since 2019.`}
      accent="emerald"
    >
      <div className="mb-5 flex flex-wrap items-center gap-x-5 gap-y-3">
        <Select id="compare-a" label="State" value={nameA} onChange={setNameA} options={options} />
        <span className="text-xs text-slate-500">against</span>
        <Select id="compare-b" value={nameB} onChange={setNameB} options={options} />
      </div>
      {nameA === nameB ? (
        <Empty>Pick two different states.</Empty>
      ) : (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <HeadToHead a={a} b={b} />
          <div className="min-w-0">
            <div className="mb-3 flex flex-wrap gap-2">
              <Pills options={METRICS} value={metricId} onChange={setMetricId} tone="emerald" />
              {indexable && <Pills options={MODES} value={mode} onChange={setMode} tone="sky" />}
            </div>
            <ChartBox
              title={
                effMode === 'index'
                  ? `${metric.label}, indexed (2019 average = 100)`
                  : `${metric.label} (${metric.unit}), monthly`
              }
              note={`${fmtMonth(lastMonth)} is month-to-date`}
            >
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={rows} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                    <CartesianGrid {...GRID} />
                    <XAxis dataKey="month" {...AXIS} {...DATE_AXIS} />
                    <YAxis
                      {...AXIS}
                      width={48}
                      tickFormatter={effMode === 'index' ? (v) => v : metric.tick}
                      domain={['auto', 'auto']}
                    />
                    <Tooltip
                      content={<ChartTooltip formatter={(v) => (v === null ? 'N/A' : fmt(v))} />}
                    />
                    <Legend {...LEGEND} />
                    <Line
                      type="monotone"
                      dataKey={nameA}
                      stroke={A}
                      strokeWidth={2}
                      dot={false}
                      isAnimationActive={false}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey={nameB}
                      stroke={B}
                      strokeWidth={2}
                      dot={false}
                      isAnimationActive={false}
                      connectNulls={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </ChartBox>
          </div>
        </div>
      )}
    </SectionCard>
  )
}
