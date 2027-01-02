import { useMemo, useState } from 'react'
import {
  ComposedChart,
  Line,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  ReferenceLine,
  Brush,
} from 'recharts'
import FlowMap from '../components/FlowMap'
import CrossBorder from '../components/CrossBorder'
import { Stage, ChartBox, Empty, ChartTooltip, LazyMount } from '../components/ui'
import { AXIS, GRID, LEGEND } from '../lib/chart'
import { zipColumns } from '../lib/data'
import { corridorName, ends, flowOf } from '../lib/corridors'
import { fmtDateShort, fmtDateLong, fmtNum } from '../lib/format'

// The corridors as a list to choose from, largest net flow first.
function CorridorList({ items, selected, onSelect }) {
  const ranked = [...items].sort((x, y) => Math.abs(y.net ?? 0) - Math.abs(x.net ?? 0))
  return (
    <ul className="border-t border-white/15">
      {ranked.map((item) => {
        const { a, b } = ends(item.key)
        const known = item.net !== null
        const { from, to, mu } = known ? flowOf(item) : { from: a, to: b, mu: null }
        const sent = from === a ? item.export : item.import
        const back = from === a ? item.import : item.export
        const on = item.key === selected
        return (
          <li key={item.key} className="border-b border-white/15">
            <button
              type="button"
              aria-pressed={on}
              onClick={() => onSelect(item.key)}
              className={`grid w-full grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-6 px-3 py-2.5 text-left transition-colors sm:grid-cols-[minmax(0,1fr)_auto_6.5rem] ${
                on ? 'bg-[#ffd77a] text-ground' : 'text-slate-100 hover:bg-white/10'
              }`}
            >
              <span className="text-base font-medium">{corridorName(from, to)}</span>
              <span
                className={`text-sm tabular-nums max-sm:col-start-1 max-sm:row-start-2 ${
                  on ? 'text-ground' : 'text-slate-300'
                }`}
              >
                {fmtNum(sent, 1)} sent, {fmtNum(back, 1)} came back
              </span>
              <span className="text-right font-display text-xl font-semibold tabular-nums">
                {known ? `${fmtNum(mu, 1)} MU` : 'N/A'}
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}

function CorridorTrend({ dailyRows, corridor: key }) {
  const { a, b } = ends(key)
  const data = useMemo(() => {
    const rows = dailyRows.filter((r) => r[key] !== null)
    // 30-day trailing mean of the same flow, to show the trend under the noise.
    const out = []
    let sum = 0
    const win = []
    for (const r of rows) {
      const v = -r[key]
      win.push(v)
      sum += v
      if (win.length > 30) sum -= win.shift()
      out.push({
        date: r.date,
        Daily: v,
        '30-day mean': win.length >= 15 ? sum / win.length : null,
      })
    }
    return out
  }, [dailyRows, key])

  return (
    <ChartBox
      title={`${corridorName(a, b)}, MU a day since 2023`}
      note="Drag the strip below to zoom"
    >
      {data.length ? (
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid {...GRID} />
              <XAxis dataKey="date" {...AXIS} tickFormatter={fmtDateShort} minTickGap={40} />
              <YAxis {...AXIS} width={44} />
              <ReferenceLine y={0} stroke="rgba(255,255,255,0.25)" />
              <Tooltip
                content={
                  <ChartTooltip formatter={(v) => (v === null ? 'N/A' : fmtNum(v, 1) + ' MU')} />
                }
                labelFormatter={fmtDateLong}
              />
              <Legend {...LEGEND} />
              <Area
                type="monotone"
                dataKey="Daily"
                stroke="#ef9d55"
                strokeOpacity={0.5}
                strokeWidth={1}
                fill="rgba(239,157,85,0.12)"
                dot={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="30-day mean"
                stroke="#ffffff"
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
              <Brush
                dataKey="date"
                height={22}
                travellerWidth={8}
                stroke="#ef9d55"
                fill="rgba(239,157,85,0.05)"
                tickFormatter={() => ''}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <Empty>No corridor data.</Empty>
      )}
    </ChartBox>
  )
}

export default function FlowsTab({ data }) {
  const dailyRows = useMemo(() => zipColumns(data.daily), [data.daily])
  const [corridor, setCorridor] = useState('wr_sr')
  const ir = data.irLatest

  return (
    <>
      <Stage
        mood="power"
        title="Where the power moved"
        subtitle={
          ir
            ? `Net energy between the five regional grids on ${fmtDateLong(ir.date)}, in million units (MU, the same as GWh). A wider band carried more. Choose one to see its history.`
            : 'No corridor data.'
        }
      >
        {ir ? (
          <div className="grid items-center gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
            <FlowMap
              flows={ir.items}
              neighbours={data.xbLatest?.items || []}
              selected={corridor}
              onSelect={setCorridor}
            />
            <div className="min-w-0">
              <CorridorList items={ir.items} selected={corridor} onSelect={setCorridor} />
              <div className="mt-8">
                <CorridorTrend dailyRows={dailyRows} corridor={corridor} />
                <p className="mt-2 text-sm text-slate-300">
                  Above zero, power flowed in the direction named. Below zero, it ran the other way.
                </p>
              </div>
            </div>
          </div>
        ) : (
          <Empty>No corridor data.</Empty>
        )}
      </Stage>
      <LazyMount heights={[1670, 915, 860]}>
        <CrossBorder xbMonthly={data.xbMonthly} xbLatest={data.xbLatest} />
      </LazyMount>
    </>
  )
}
