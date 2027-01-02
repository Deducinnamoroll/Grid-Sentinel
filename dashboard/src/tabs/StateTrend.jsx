/** One state's trend and forecast. */
import { ChartBox, ChartTooltip, Select, Pills, Empty } from '../components/ui'
import { useMemo, useState } from 'react'
import {
  ResponsiveContainer,
  ComposedChart,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Area,
  Line,
  LineChart,
  Brush,
} from 'recharts'
import { GRID, AXIS, DATE_AXIS } from '../lib/chart'
import { zipColumns } from '../lib/data'
import { fmtMW, fmtNum, fmtDayMonth, fmtMonth, REGION_NAMES } from '../lib/format'
import { REGION_LIGHT } from '../lib/colors'

const TREND_METRICS = [
  {
    id: 'peak',
    label: 'Peak demand (MW)',
    fmt: (v) => fmtMW(v),
    tick: (v) => (v >= 1000 ? Math.round(v / 1000) + 'k' : v),
  },
  {
    id: 'energy',
    label: 'Energy met (MU/day)',
    fmt: (v) => fmtNum(v, 1) + ' MU/day',
    tick: (v) => v,
  },
  {
    id: 'shortage',
    label: 'Energy shortage (MU/day)',
    fmt: (v) => fmtNum(v, 3) + ' MU/day',
    tick: (v) => v,
  },
]

const fmtRange = (v) =>
  v == null ? 'N/A' : Array.isArray(v) ? `${fmtNum(v[0])} to ${fmtNum(v[1])} MW` : fmtNum(v) + ' MW'

// The selected state's peak-demand forecast (ML/Study1/predict_states.py):
// next forecast, live accuracy against a same-weekday-last-week baseline, and
// the last 90 days of forecast vs actual, and the 2024-2026 backtest verdict
// (paper_eval.py part 5), flagged where the model did not clearly beat naive.
export function StateForecast({ fc, entity, className }) {
  const state = entity?.name
  const color = REGION_LIGHT[entity?.region] || '#34d399'
  const rows = useMemo(
    () =>
      fc
        ? fc.recent.date.map((d, i) => ({
            date: d,
            '80% range':
              fc.recent.lower?.[i] != null && fc.recent.upper?.[i] != null
                ? [fc.recent.lower[i], fc.recent.upper[i]]
                : null,
            Forecast: fc.recent.forecast[i],
            Actual: fc.recent.actual[i],
          }))
        : [],
    [fc],
  )
  if (!fc) return null
  const day = fmtDayMonth
  const live = fc.live
  const baselines = live ? [live.latestDayMape, live.lastWeekMape].filter((v) => v !== null) : []
  const better = baselines.length > 0 && live.mape < Math.min(...baselines)
  const bt = fc.backtest
  return (
    <ChartBox
      className={className}
      title={`${state}: daily peak forecast vs actual (MW)`}
      note="Two days ahead, with the state's weather forecast where it has one; shaded: 80% range"
    >
      <div className="mb-3 flex flex-wrap gap-x-6 gap-y-1 text-sm text-slate-400">
        <span>
          Next:{' '}
          <span className="font-medium tabular-nums text-slate-100">
            {fmtNum(fc.latest.predicted)} MW
          </span>{' '}
          for {day(fc.latest.target)}
          {fc.latest.lower != null && fc.latest.upper != null && (
            <span className="text-slate-400">
              {' '}
              (80% range {fmtNum(fc.latest.lower)} to {fmtNum(fc.latest.upper)})
            </span>
          )}
        </span>
        {live && (
          <span>
            Live error{' '}
            <span
              className={`font-medium tabular-nums ${better ? 'text-emerald-300' : 'text-amber-300'}`}
            >
              {live.mape.toFixed(1)}%
            </span>{' '}
            over {live.n} days
            {baselines.length > 0 && (
              <>
                {' '}
                (simply repeating the latest day: {live.latestDayMape?.toFixed(1) ?? 'N/A'}%, the
                same day last week: {live.lastWeekMape?.toFixed(1) ?? 'N/A'}%)
              </>
            )}
          </span>
        )}
      </div>
      {bt && !bt.beatsNaive && (
        <p className="mb-3 border-l-2 border-amber-400/70 pl-3 text-sm leading-relaxed text-amber-200/90">
          Treat this forecast as a rough guide. In a 2024 to 2026 backtest it was not clearly better
          than simply repeating the latest day ({bt.mape.toFixed(1)}% against {bt.naive.toFixed(1)}%
          average error, a gap within chance once 38 areas are tested), because {state}'s peak{' '}
          {bt.naive >= 8
            ? 'jumps from day to day in ways the model cannot see coming'
            : 'changes little from day to day, so yesterday is already a good guess'}
          .
        </p>
      )}
      {bt && bt.beatsNaive && (
        <p className="mb-3 text-sm text-slate-400">
          2024 to 2026 backtest: {bt.mape.toFixed(1)}% average error, against {bt.naive.toFixed(1)}%
          for repeating the latest day.
        </p>
      )}
      <div className="h-48">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 4, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="date" {...AXIS} tickFormatter={day} minTickGap={40} />
            <YAxis
              {...AXIS}
              width={48}
              domain={['auto', 'auto']}
              tickFormatter={(v) => (v >= 1000 ? Math.round(v / 1000) + 'k' : v)}
            />
            <Tooltip content={<ChartTooltip formatter={fmtRange} />} />
            <Area
              type="monotone"
              dataKey="80% range"
              stroke="none"
              fill="#f8fafc"
              fillOpacity={0.1}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="Actual"
              stroke={color}
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="Forecast"
              stroke="#f8fafc"
              strokeDasharray="4 3"
              strokeWidth={1.5}
              dot={false}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </ChartBox>
  )
}

// The state's year in one line of figures.
function StateRecord({ entity }) {
  const growth = entity.growthPct
  const figures = [
    ['Energy in a year', `${fmtNum(entity.energyMu)} MU`],
    ['Highest peak', fmtMW(entity.peakMw)],
    [
      'Growth',
      growth === null || growth === undefined
        ? 'N/A'
        : `${growth > 0 ? '+' : ''}${growth.toFixed(1)}%`,
    ],
    [
      'Shortage',
      entity.shortageDays
        ? `${fmtNum(entity.shortageMu, 1)} MU, ${entity.shortageDays} days`
        : 'None',
    ],
  ]
  return (
    <>
      <p className="text-base text-slate-300">{REGION_NAMES[entity.region]} region</p>
      <dl className="mb-6 mt-4 flex flex-wrap gap-x-9 gap-y-3">
        {figures.map(([label, value]) => (
          <div key={label}>
            <dt className="text-[15px] text-slate-300">{label}</dt>
            <dd className="font-display text-xl font-semibold tabular-nums text-slate-50">
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </>
  )
}

export function StateTrend({ data, selected, onSelect }) {
  const [metricId, setMetricId] = useState('peak')
  const metric = TREND_METRICS.find((m) => m.id === metricId)
  const options = useMemo(() => {
    const states = data.entities
      .filter((e) => e.isState)
      .map((e) => e.name)
      .sort()
    const others = data.entities
      .filter((e) => !e.isState)
      .map((e) => e.name)
      .sort()
    return [
      ...states.map((n) => ({ value: n, label: n })),
      ...others.map((n) => ({ value: n, label: `${n} (grid entity)` })),
    ]
  }, [data.entities])
  const rows = useMemo(() => {
    const h = data.history[selected]
    if (!h) return []
    return zipColumns(h).map((r, i) => ({ month: fmtMonth(data.months[i]), value: r[metricId] }))
  }, [data, selected, metricId])
  const firstIdx = rows.findIndex((r) => r.value !== null)
  const shown = firstIdx > 0 ? rows.slice(firstIdx) : rows
  const lastMonth = data.months[data.months.length - 1]
  // Line takes the selected state's region colour, same as its ranking chip.
  const entity = data.entities.find((e) => e.name === selected)
  const lineColor = REGION_LIGHT[entity?.region] || '#34d399'

  return (
    <div className="min-w-0">
      <Select
        id="state-trend-select"
        label="State"
        value={selected}
        onChange={onSelect}
        options={options}
      />
      <h3 className="mt-4 font-display text-4xl font-semibold text-slate-50">{selected}</h3>
      {entity && <StateRecord entity={entity} />}
      <div className="mb-4">
        <Pills options={TREND_METRICS} value={metricId} onChange={setMetricId} />
      </div>
      <ChartBox
        title={`${metric.label}, month by month`}
        note={`${fmtMonth(lastMonth)} is month-to-date`}
      >
        {shown.length ? (
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={shown} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid {...GRID} />
                <XAxis dataKey="month" {...AXIS} {...DATE_AXIS} />
                <YAxis {...AXIS} tickFormatter={metric.tick} width={48} />
                <Tooltip
                  content={<ChartTooltip formatter={(v) => (v === null ? 'N/A' : metric.fmt(v))} />}
                />
                <Line
                  type="monotone"
                  dataKey="value"
                  name={metric.label}
                  stroke={lineColor}
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
                <Brush
                  dataKey="month"
                  height={22}
                  travellerWidth={8}
                  stroke={lineColor}
                  fill="rgba(255,255,255,0.03)"
                  tickFormatter={() => ''}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <Empty>No history for {selected}.</Empty>
        )}
      </ChartBox>
    </div>
  )
}
