/** What is left for the rest of the fleet once sun and wind are taken off. */
import { useMemo, useState } from 'react'
import {
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  ReferenceDot,
} from 'recharts'
import { SectionCard, ChartBox, ChartTooltip, Facts, Select } from './ui'
import { AXIS, GRID, LEGEND, TIME_AXIS } from '../lib/chart'
import { fmtMonth, fmtMW } from '../lib/format'
import { SOURCE_COLORS } from '../lib/colors'

const REST = '#4d8390'
const kTick = (v) => (Math.abs(v) >= 1000 ? `${Math.round(v / 1000)}k` : v)

function profileRows(duck, month, lastYear) {
  const now = duck.profiles[month]
  const before = duck.profiles[lastYear]
  const net = (p, i) =>
    p.demand[i] === null ? null : p.demand[i] - (p.solar[i] || 0) - (p.wind[i] || 0)
  return duck.slots.map((time, i) => ({
    time,
    Demand: now.demand[i],
    'Net demand': net(now, i),
    Wind: now.wind[i],
    Solar: now.solar[i],
    before: before ? net(before, i) : null,
  }))
}

// Labels a turning point on the net demand line.
function mark(row, text, position) {
  return (
    <ReferenceDot
      x={row.time}
      y={row['Net demand']}
      r={5}
      fill="#fff"
      stroke="#202a2f"
      strokeWidth={2}
      label={{ value: text, position, offset: 12, fill: '#fff', fontSize: 14, fontWeight: 600 }}
    />
  )
}

export default function DuckCurve({ duck }) {
  const latest = duck.months[duck.months.length - 1]
  const [month, setMonth] = useState(latest)
  const [y, m] = month.split('-')
  const lastYear = `${Number(y) - 1}-${m}`
  const hasLastYear = Boolean(duck.profiles[lastYear])
  const rows = useMemo(() => profileRows(duck, month, lastYear), [duck, month, lastYear])

  const known = rows.filter((r) => r['Net demand'] !== null)
  const low = known.reduce((a, r) => (r['Net demand'] < a['Net demand'] ? r : a))
  const high = known.reduce((a, r) => (r['Net demand'] > a['Net demand'] ? r : a))
  const peakSolar = Math.max(...rows.map((r) => r.Solar ?? 0))
  const swing = high['Net demand'] - low['Net demand']

  return (
    <SectionCard
      title="The duck curve"
      subtitle="An average day in the month you choose. Solar and wind sit on top; the blue below is net demand, what coal, hydro and the rest must still supply. It sags while the sun is up and climbs hard into the evening."
    >
      <div className="grid gap-x-10 gap-y-6 lg:grid-cols-[15rem_minmax(0,1fr)]">
        <div>
          <Select
            id="duck-month"
            label="Month"
            value={month}
            onChange={setMonth}
            options={[...duck.months].reverse().map((value) => ({
              value,
              label: fmtMonth(value) + (value === latest ? ' (to date)' : ''),
            }))}
          />
          <Facts
            className="mt-5 max-lg:grid max-lg:grid-cols-2 max-lg:gap-x-8"
            items={[
              { label: 'Swing the fleet must follow', value: fmtMW(swing) },
              { label: 'Solar at its highest', value: fmtMW(peakSolar) },
              {
                label: 'Net demand, lowest',
                value: fmtMW(low['Net demand']),
                sub: `at ${low.time}`,
              },
              {
                label: 'Net demand, highest',
                value: fmtMW(high['Net demand']),
                sub: `at ${high.time}`,
              },
            ]}
          />
        </div>
        <ChartBox
          title={`Average day in ${fmtMonth(month)}, MW`}
          note="15-minute readings, November 2024 onward"
        >
          <div className="h-[22rem] lg:h-[28rem]">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={rows} margin={{ top: 16, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid {...GRID} />
                <XAxis dataKey="time" {...AXIS} {...TIME_AXIS} />
                <YAxis {...AXIS} tickFormatter={kTick} width={44} />
                <Tooltip content={<ChartTooltip formatter={(v) => fmtMW(v)} />} />
                <Legend {...LEGEND} />
                <Area
                  dataKey="Net demand"
                  stackId="day"
                  stroke="#8fd0dd"
                  strokeWidth={2.5}
                  fill={REST}
                  fillOpacity={0.55}
                  isAnimationActive={false}
                />
                <Area
                  dataKey="Wind"
                  stackId="day"
                  stroke="none"
                  fill={SOURCE_COLORS.wind}
                  fillOpacity={0.9}
                  isAnimationActive={false}
                />
                <Area
                  dataKey="Solar"
                  stackId="day"
                  stroke="none"
                  fill={SOURCE_COLORS.solar}
                  fillOpacity={0.9}
                  isAnimationActive={false}
                />
                <Line
                  dataKey="Demand"
                  stroke="#fffdf7"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
                {hasLastYear && (
                  <Line
                    dataKey="before"
                    name={`Net demand, ${fmtMonth(lastYear)}`}
                    stroke="#fffdf7"
                    strokeDasharray="5 5"
                    strokeWidth={1.5}
                    dot={false}
                    isAnimationActive={false}
                  />
                )}
                {mark(low, `${kTick(low['Net demand'])} at ${low.time}`, 'bottom')}
                {mark(high, `${kTick(high['Net demand'])} at ${high.time}`, 'top')}
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </ChartBox>
      </div>
    </SectionCard>
  )
}
