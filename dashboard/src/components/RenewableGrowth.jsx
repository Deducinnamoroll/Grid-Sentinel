/** Seven years of sun, wind and water, and where they stand today. */
import {
  AreaChart,
  Area,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  Brush,
} from 'recharts'
import { SectionCard, Stage, ChartBox, ChartTooltip } from './ui'
import { AXIS, GRID, LEGEND, DATE_AXIS } from '../lib/chart'
import { fmtNum, fmtPct, fmtMW, fmtDateLong, REGION_NAMES, pctTick } from '../lib/format'
import { SOURCE_COLORS } from '../lib/colors'

const SOURCES = ['hydro', 'wind', 'solar']
const monthName = (ym) => fmtDateLong(`${ym}-01`).replace(/^1 /, '')
const perDay = (r, key) => r[key] / r.days
const kTick = (v) => (Math.abs(v) >= 1000 ? `${Math.round(v / 1000)}k` : v)

export function GrowthStage({ monthly, data }) {
  const first = data.yearly[0]
  // Not the newest year: in January that is a handful of winter days.
  const last = data.yearly.findLast((r) => r.days >= 330)
  const multiple = perDay(last, 'solar') / perDay(first, 'solar')
  const lastFull = monthly.length > 1 ? monthly[monthly.length - 2] : null
  const rec = data.records
  const figures = [
    lastFull && [
      fmtPct(lastFull.resShare),
      `of generation was renewable in ${monthName(lastFull.month)}, the last full month, hydro not counted`,
    ],
    [
      `${fmtNum(rec.maxSolarDay.value)} MU`,
      `is the most solar in one day, on ${fmtDateLong(rec.maxSolarDay.date)}`,
    ],
    [
      fmtMW(rec.maxSolarSlot.value),
      `is the most solar at one moment, ${rec.maxSolarSlot.time} on ${fmtDateLong(rec.maxSolarSlot.date)}`,
    ],
  ].filter(Boolean)

  return (
    <Stage
      mood="sun"
      title={`Solar made ${multiple.toFixed(1)} times as much in ${last.year} as in ${first.year}`}
      subtitle="Average energy a day in each month, in MU. Solar passed wind in 2020 and has pulled away since. Wind and hydro peak with the monsoon."
    >
      <div className="h-[24rem] lg:h-[32rem]">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={monthly} margin={{ top: 8, right: 4, left: 0, bottom: 0 }}>
            <defs>
              {SOURCES.map((s) => (
                <linearGradient key={s} id={`fill-${s}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={SOURCE_COLORS[s]} stopOpacity="1" />
                  <stop offset="100%" stopColor={SOURCE_COLORS[s]} stopOpacity="0.62" />
                </linearGradient>
              ))}
            </defs>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="label" {...AXIS} {...DATE_AXIS} />
            <YAxis {...AXIS} width={44} />
            <Tooltip content={<ChartTooltip formatter={(v) => `${fmtNum(v, 1)} MU/day`} />} />
            <Legend {...LEGEND} />
            {SOURCES.map((s) => (
              <Area
                key={s}
                type="monotone"
                dataKey={s}
                name={s[0].toUpperCase() + s.slice(1)}
                stackId="g"
                stroke={SOURCE_COLORS[s]}
                fill={`url(#fill-${s})`}
                fillOpacity={1}
                strokeWidth={1}
                isAnimationActive={false}
              />
            ))}
            <Brush
              dataKey="label"
              height={22}
              travellerWidth={8}
              stroke={SOURCE_COLORS.solar}
              fill="rgba(0,0,0,0.25)"
              tickFormatter={() => ''}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
      <dl className="mt-8 grid gap-x-12 gap-y-5 md:grid-cols-3">
        {figures.map(([value, text]) => (
          <div key={text} className="flex flex-col-reverse justify-end">
            <dt className="mt-1 max-w-sm text-base leading-snug text-slate-100">{text}</dt>
            <dd className="font-display text-4xl font-semibold tabular-nums text-[#ffd467]">
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </Stage>
  )
}

function ShareChart({ monthly }) {
  return (
    <ChartBox title="Share of all generation, by month">
      <div className="h-[20rem] lg:h-[33rem]">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={monthly} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="label" {...AXIS} {...DATE_AXIS} />
            <YAxis {...AXIS} tickFormatter={pctTick} width={44} />
            <Tooltip
              content={
                <ChartTooltip formatter={(v) => (v === null ? 'N/A' : `${v.toFixed(1)}%`)} />
              }
            />
            <Legend {...LEGEND} />
            <Line
              type="monotone"
              dataKey="nonFossilShare"
              name="Non-fossil: renewables, hydro and nuclear"
              stroke="#5bb9cb"
              strokeWidth={2.5}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="resShare"
              name="Renewables: solar, wind and other"
              stroke={SOURCE_COLORS.solar}
              strokeWidth={2.5}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </ChartBox>
  )
}

function YearBars({ yearly }) {
  const rows = yearly.map((r, i) => ({
    year: r.days < 330 && i === yearly.length - 1 ? `${r.year} so far` : String(r.year),
    Solar: perDay(r, 'solar'),
    Wind: perDay(r, 'wind'),
  }))
  return (
    <ChartBox title="Solar against wind, MU a day in each year">
      <div className="h-60">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} barGap={1} margin={{ top: 8, right: 0, left: 0, bottom: 0 }}>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="year" {...AXIS} />
            <YAxis {...AXIS} width={40} />
            <Tooltip
              content={<ChartTooltip formatter={(v) => `${fmtNum(v, 0)} MU/day`} />}
              cursor={{ fill: 'rgba(255,255,255,0.05)' }}
            />
            <Legend {...LEGEND} />
            {['Solar', 'Wind'].map((s) => (
              <Bar
                key={s}
                dataKey={s}
                fill={SOURCE_COLORS[s.toLowerCase()]}
                isAnimationActive={false}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartBox>
  )
}

function RegionBars({ regional }) {
  const rows = regional.map((r) => ({
    region: REGION_NAMES[r.region],
    Solar: r.solar,
    Wind: r.wind,
  }))
  return (
    <ChartBox title="Which regions made it, MU in the last 365 days">
      <div className="h-60">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={rows}
            layout="vertical"
            margin={{ top: 4, right: 16, left: 0, bottom: 4 }}
          >
            <CartesianGrid stroke="rgba(255,255,255,0.06)" horizontal={false} />
            <XAxis type="number" {...AXIS} tickFormatter={kTick} />
            <YAxis type="category" dataKey="region" {...AXIS} width={104} />
            <Tooltip
              content={<ChartTooltip formatter={(v) => `${fmtNum(v, 0)} MU`} />}
              cursor={{ fill: 'rgba(255,255,255,0.05)' }}
            />
            {['Solar', 'Wind'].map((s) => (
              <Bar
                key={s}
                dataKey={s}
                stackId="r"
                fill={SOURCE_COLORS[s.toLowerCase()]}
                isAnimationActive={false}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartBox>
  )
}

export function GrowthDetail({ monthly, data }) {
  return (
    <SectionCard title="How much of the mix, and from where">
      <div className="grid gap-x-12 gap-y-8 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <ShareChart monthly={monthly} />
        <div className="space-y-8">
          <YearBars yearly={data.yearly} />
          <RegionBars regional={data.regional} />
        </div>
      </div>
    </SectionCard>
  )
}
