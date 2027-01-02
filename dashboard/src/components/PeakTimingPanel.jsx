import { useMemo } from 'react'
import {
  ComposedChart,
  Line,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts'
import { SectionCard, ChartBox, ChartTooltip } from './ui'
import { AXIS, GRID, LEGEND, DATE_AXIS } from '../lib/chart'
import { zipColumns } from '../lib/data'
import { fmtMonth, fmtNum, pctTick } from '../lib/format'

const kTick = (v) => Math.round(v / 1000) + 'k'

function HourGrid({ months, counts }) {
  // Rows: months; columns: hour of day; shade = share of that month's days
  // whose national peak fell in that hour.
  return (
    // Fits a phone without scrolling sideways: the evening and midday peaks
    // were off-screen behind a 640 px minimum width (found 2026-11-23).
    <div className="overflow-x-auto">
      <div className="sm:min-w-[640px]">
        <div
          className="ml-[4.5rem] grid grid-cols-24 gap-px text-sm text-slate-400"
          style={{ gridTemplateColumns: 'repeat(24, minmax(0, 1fr))' }}
        >
          {Array.from({ length: 24 }, (_, h) => (
            <div key={h} className={`text-center ${h % 6 ? 'invisible sm:visible' : ''}`}>
              {h % 3 === 0 ? String(h).padStart(2, '0') : ''}
            </div>
          ))}
        </div>
        {months.map((m, i) => {
          const total = counts[i].reduce((a, b) => a + b, 0) || 1
          return (
            <div key={m} className="mt-px flex items-center">
              <div className="w-[4.5rem] shrink-0 whitespace-nowrap pr-2 text-right text-sm text-slate-400">
                {fmtMonth(m)}
              </div>
              <div
                className="grid flex-1 gap-px"
                style={{ gridTemplateColumns: 'repeat(24, minmax(0, 1fr))' }}
              >
                {counts[i].map((c, h) => (
                  <div
                    key={h}
                    className="h-4 rounded-[2px] xl:h-[1.15rem]"
                    style={{
                      background: c
                        ? `rgba(251,191,36,${0.15 + 0.85 * (c / total)})`
                        : 'rgba(255,255,255,0.03)',
                    }}
                    title={`${fmtMonth(m)}, ${String(h).padStart(2, '0')}:00 to ${String(h).padStart(2, '0')}:59: ${c} of ${total} days`}
                  />
                ))}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

export default function PeakTimingPanel({ timing }) {
  const rows = useMemo(
    () =>
      zipColumns(timing.monthly).map((r) => ({
        label: fmtMonth(r.month),
        'Peak in solar hours': r.solarPeak,
        'Peak outside solar hours': r.nonSolarPeak,
        'Days the solar-hour peak was higher (%)': r.solarWinsShare,
        'Shortage in solar hours': r.solarShortage,
        'Shortage outside solar hours': r.nonSolarShortage,
      })),
    [timing.monthly],
  )
  const fmt = (v, name) =>
    v === null ? 'N/A' : name.includes('%') ? v.toFixed(0) + '%' : fmtNum(v) + ' MW'

  return (
    <SectionCard
      title="When the peak happens"
      subtitle="Solar is moving India's daily peak. NLDC reports the highest demand met inside solar hours and outside them separately (from May 2023), and the minute the national peak was reached."
      accent="amber"
    >
      <ChartBox
        title="The hour the national peak was reached"
        note="Brighter: on more days that month"
      >
        <HourGrid months={timing.hourMonths} counts={timing.hourCounts} />
      </ChartBox>
      <div className="mt-8 grid gap-x-12 gap-y-8 lg:grid-cols-2">
        <ChartBox
          title="Average daily peak, inside vs outside solar hours (MW)"
          note="Bars: share of days the solar-hour peak was higher"
        >
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={rows} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid {...GRID} />
                <XAxis dataKey="label" {...AXIS} {...DATE_AXIS} />
                <YAxis
                  yAxisId="mw"
                  {...AXIS}
                  tickFormatter={kTick}
                  width={44}
                  domain={['auto', 'auto']}
                />
                <YAxis
                  yAxisId="pct"
                  orientation="right"
                  {...AXIS}
                  domain={[0, 100]}
                  tickFormatter={pctTick}
                  width={40}
                />
                <Tooltip content={<ChartTooltip formatter={fmt} />} />
                <Legend {...LEGEND} />
                <Bar
                  yAxisId="pct"
                  dataKey="Days the solar-hour peak was higher (%)"
                  fill="rgba(251,191,36,0.18)"
                  isAnimationActive={false}
                />
                <Line
                  yAxisId="mw"
                  type="monotone"
                  dataKey="Peak in solar hours"
                  stroke="#fbbf24"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  yAxisId="mw"
                  type="monotone"
                  dataKey="Peak outside solar hours"
                  stroke="#a78bfa"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </ChartBox>

        <ChartBox title="Average shortage at those peaks (MW)">
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={rows} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid {...GRID} />
                <XAxis dataKey="label" {...AXIS} {...DATE_AXIS} />
                <YAxis {...AXIS} width={44} />
                <Tooltip content={<ChartTooltip formatter={fmt} />} />
                <Legend {...LEGEND} />
                <Bar dataKey="Shortage in solar hours" fill="#d97706" isAnimationActive={false} />
                <Bar
                  dataKey="Shortage outside solar hours"
                  fill="#8b5cf6"
                  isAnimationActive={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </ChartBox>
      </div>
      <p className="mt-6 max-w-4xl text-base leading-relaxed text-slate-200">
        In winter the day's highest demand comes while the sun is up on nearly every day; in the
        monsoon and autumn it often comes after dark. Shortage is one-sided: in{' '}
        {
          rows.filter(
            (r) => (r['Shortage outside solar hours'] ?? 0) > (r['Shortage in solar hours'] ?? 0),
          ).length
        }{' '}
        of {rows.length} months more demand went unmet outside solar hours, when solar has gone and
        the evening load is still high.
      </p>
    </SectionCard>
  )
}
