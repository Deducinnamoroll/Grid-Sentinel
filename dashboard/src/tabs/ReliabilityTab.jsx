import { LazyMount } from '../components/ui'
import { useMemo } from 'react'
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
import DrawalPanel from '../components/DrawalPanel'
import StressCalendar from '../components/StressCalendar'
import ShortageDrivers from '../components/ShortageDrivers'
import { SectionCard, ChartBox, ChartTooltip } from '../components/ui'
import { AXIS, GRID, LEGEND, DATE_AXIS } from '../lib/chart'
import { zipColumns } from '../lib/data'
import {
  fmtMonth,
  fmtNum,
  fmtPct,
  fmtMW,
  fmtDateShort,
  fmtDateLong,
  REGION_NAMES,
  pctTick,
} from '../lib/format'
import { REGION_COLORS, CAT } from '../lib/colors'

const REGIONS = ['NR', 'WR', 'SR', 'ER', 'NER']
const kTick = (v) => (Math.abs(v) >= 1000 ? Math.round(v / 1000) + 'k' : v)

function monthlyBands(daily) {
  const by = new Map()
  for (const r of daily) {
    if (r.inBand === null) continue
    const m = r.date.slice(0, 7)
    if (!by.has(m)) by.set(m, { n: 0, below: 0, inBand: 0, above: 0 })
    const a = by.get(m)
    a.n += 1
    a.below += r.below || 0
    a.inBand += r.inBand || 0
    a.above += r.above || 0
  }
  return [...by.entries()].map(([m, a]) => ({
    label: fmtMonth(m),
    'Below 49.9 Hz': a.below / a.n,
    'In band (49.9 to 50.05 Hz)': a.inBand / a.n,
    'Above 50.05 Hz': a.above / a.n,
  }))
}

function RegionBars({ title, cols, unit, digits, height = 'h-80' }) {
  const rows = useMemo(
    () =>
      zipColumns(cols).map((r) => ({
        ...Object.fromEntries(REGIONS.map((k) => [REGION_NAMES[k], r[k]])),
        label: fmtMonth(r.month),
      })),
    [cols],
  )
  return (
    <ChartBox title={title}>
      <div className={height}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="label" {...AXIS} {...DATE_AXIS} />
            <YAxis {...AXIS} tickFormatter={kTick} width={44} />
            <Tooltip
              content={
                <ChartTooltip
                  formatter={(v) => (v === null ? 'N/A' : `${fmtNum(v, digits)} ${unit}`)}
                />
              }
              cursor={{ fill: 'rgba(255,255,255,0.04)' }}
            />
            <Legend {...LEGEND} />
            {REGIONS.map((k) => (
              <Bar
                key={k}
                dataKey={REGION_NAMES[k]}
                stackId="r"
                fill={REGION_COLORS[k]}
                isAnimationActive={false}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartBox>
  )
}

// The newest report's four reliability figures, as the calendar's last word.
function LatestDay({ latest }) {
  const figures = [
    [fmtPct(latest.inBand), 'of the day inside 49.9 to 50.05 Hz'],
    [latest.fvi === null ? 'N/A' : latest.fvi.toFixed(3), 'frequency variation index'],
    [fmtMW(latest.outage), 'of plant on forced outage'],
    [`${fmtNum(latest.shortageMu, 2)} MU`, 'of demand not served'],
  ]
  return (
    <div className="mt-10 grid gap-x-12 gap-y-5 lg:grid-cols-[14rem_minmax(0,1fr)]">
      <h3 className="font-display text-2xl font-semibold leading-tight text-slate-50">
        {fmtDateLong(latest.date)}, the latest day
      </h3>
      <dl className="grid grid-cols-2 gap-x-10 gap-y-5 lg:flex lg:flex-wrap lg:justify-between">
        {figures.map(([value, text]) => (
          <div key={text} className="flex flex-col-reverse justify-end">
            <dt className="text-[15px] text-slate-200">{text}</dt>
            <dd className="font-display text-3xl font-semibold tabular-nums text-slate-50">
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

export default function ReliabilityTab({ data }) {
  const daily = useMemo(() => zipColumns(data.daily), [data.daily])
  const bands = useMemo(() => monthlyBands(daily), [daily])
  const latest = daily[daily.length - 1]
  const fviRows = useMemo(
    () => daily.filter((r) => r.fvi !== null).map((r) => ({ date: r.date, FVI: r.fvi })),
    [daily],
  )

  return (
    <>
      {data.calendar && (
        <StressCalendar calendar={data.calendar}>
          <LatestDay latest={latest} />
        </StressCalendar>
      )}

      <LazyMount heights={[1290, 1159, 700]}>
        <SectionCard
          title="Holding 50 Hz"
          subtitle="Frequency drifts up when generation runs ahead of demand and down when it falls behind. The grid code asks for 49.9 to 50.05 Hz."
        >
          <div className="grid gap-x-12 gap-y-8 lg:grid-cols-2">
            <ChartBox title="Share of the day in each band, by month">
              <div className="h-96">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={bands} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                    <CartesianGrid {...GRID} />
                    <XAxis dataKey="label" {...AXIS} {...DATE_AXIS} />
                    <YAxis
                      {...AXIS}
                      domain={[0, 100]}
                      ticks={[0, 25, 50, 75, 100]}
                      allowDataOverflow
                      tickFormatter={pctTick}
                      width={40}
                    />
                    <Tooltip content={<ChartTooltip formatter={(v) => v.toFixed(1) + '%'} />} />
                    <Legend {...LEGEND} />
                    <Area
                      type="monotone"
                      dataKey="Below 49.9 Hz"
                      stackId="f"
                      stroke={CAT[4]}
                      fill={CAT[4]}
                      fillOpacity={0.55}
                      isAnimationActive={false}
                    />
                    <Area
                      type="monotone"
                      dataKey="In band (49.9 to 50.05 Hz)"
                      stackId="f"
                      stroke={CAT[3]}
                      fill={CAT[3]}
                      fillOpacity={0.45}
                      isAnimationActive={false}
                    />
                    <Area
                      type="monotone"
                      dataKey="Above 50.05 Hz"
                      stackId="f"
                      stroke={CAT[0]}
                      fill={CAT[0]}
                      fillOpacity={0.55}
                      isAnimationActive={false}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </ChartBox>
            <ChartBox
              title="Frequency variation index each day, lower is steadier"
              note="Drag the strip below to zoom"
            >
              <div className="h-96">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={fviRows} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                    <CartesianGrid {...GRID} />
                    <XAxis dataKey="date" {...AXIS} tickFormatter={fmtDateShort} minTickGap={40} />
                    <YAxis {...AXIS} width={44} />
                    <Tooltip
                      content={<ChartTooltip formatter={(v) => v.toFixed(3)} />}
                      labelFormatter={fmtDateLong}
                    />
                    <Line
                      type="monotone"
                      dataKey="FVI"
                      stroke="#fb7185"
                      strokeWidth={1.5}
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Brush
                      dataKey="date"
                      height={22}
                      travellerWidth={8}
                      stroke="#fb7185"
                      fill="rgba(251,113,133,0.05)"
                      tickFormatter={() => ''}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </ChartBox>
          </div>
          <p className="mt-6 max-w-4xl text-base leading-relaxed text-slate-200">
            In every year since 2019, the grid has spent between 1.5 and 3.5 times as long{' '}
            <span className="font-semibold text-slate-50">above</span> the band (generation running
            ahead of load) as below it.
          </p>
        </SectionCard>
      </LazyMount>

      <LazyMount heights={[937, 945, 526]}>
        <SectionCard
          title="Plant that broke down, and demand that went unmet"
          subtitle="Monthly averages, stacked by region."
        >
          <div className="grid gap-x-12 gap-y-8 lg:grid-cols-2">
            <RegionBars
              title="Capacity on forced outage, MW"
              cols={data.outageMonthly}
              unit="MW"
              digits={0}
            />
            <RegionBars
              title="Energy not served, MU a day"
              cols={data.shortageMonthly}
              unit="MU/day"
              digits={2}
            />
          </div>
        </SectionCard>
      </LazyMount>

      <LazyMount heights={[1570, 1030, 967]}>
        {data.coalShortage && <ShortageDrivers coal={data.coalShortage} />}
      </LazyMount>

      <LazyMount heights={[1650, 1390, 1300]}>
        {data.drawal && <DrawalPanel drawal={data.drawal} />}
      </LazyMount>

      <LazyMount heights={[600, 486, 486]}>
        <SectionCard
          title="Year by year"
          subtitle="Calendar-year averages. Days counts the days with a published report."
          accent="rose"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-sm text-slate-400">
                <tr>
                  <th className="py-2 font-medium">Year</th>
                  <th className="py-2 text-right font-medium">In band</th>
                  <th className="py-2 text-right font-medium">Avg. FVI</th>
                  <th className="py-2 text-right font-medium">Avg. forced outage</th>
                  <th className="py-2 text-right font-medium">Energy not served</th>
                  <th className="py-2 text-right font-medium">Days</th>
                </tr>
              </thead>
              <tbody>
                {data.yearly.map((r) => (
                  <tr key={r.year} className="border-t border-white/5">
                    <td className="py-2 text-slate-300">{r.year}</td>
                    <td className="py-2 text-right tabular-nums text-slate-300">
                      {fmtPct(r.inBand)}
                    </td>
                    <td className="py-2 text-right tabular-nums text-slate-300">
                      {r.fvi === null ? 'N/A' : r.fvi.toFixed(3)}
                    </td>
                    <td className="py-2 text-right tabular-nums text-slate-300">
                      {fmtMW(r.outage)}
                    </td>
                    <td className="py-2 text-right tabular-nums text-slate-300">
                      {fmtNum(r.shortageMu, 0)} MU
                    </td>
                    <td className="py-2 text-right tabular-nums text-slate-400">{r.days}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      </LazyMount>
    </>
  )
}
