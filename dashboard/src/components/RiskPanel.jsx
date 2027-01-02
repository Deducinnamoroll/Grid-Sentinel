import { fmtDateLong, pctTick } from '../lib/format'
import { useMemo, useState } from 'react'
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts'
import { LEGEND, TIME_AXIS } from '../lib/chart'
import { SectionCard, Facts, Empty, ChartTooltip, Select } from './ui'

const percent = (p, digits = 1) => (p === null ? 'N/A' : `${(p * 100).toFixed(digits)}%`)

export default function RiskPanel({ risk }) {
  const uniqueDates = useMemo(() => [...new Set(risk.map((r) => r.date))].sort().reverse(), [risk])
  const [selectedDate, setSelectedDate] = useState(null)

  if (!risk.length) {
    return (
      <SectionCard title="Today's grid risk timeline">
        <Empty>
          Risk timeline is empty.{' '}
          <code className="rounded bg-white/10 px-1.5 py-0.5">ML/Study2/predict.py</code> runs daily
          via CI. Check back after the next run.
        </Empty>
      </SectionCard>
    )
  }

  const activeDate =
    selectedDate && uniqueDates.includes(selectedDate) ? selectedDate : uniqueDates[0]
  const isLatest = activeDate === uniqueDates[0]
  const dayRows = risk
    .filter((r) => r.date === activeDate)
    .sort((a, b) => a.time.localeCompare(b.time))

  const violProbs = dayRows.map((r) => r.violation_prob).filter((v) => v !== null)
  const rampProbs = dayRows.map((r) => r.ramp_prob).filter((v) => v !== null)
  const peakViol = dayRows.find((r) => r.violation_prob === Math.max(...violProbs))
  const peakRamp = dayRows.find((r) => r.ramp_prob === Math.max(...rampProbs))

  const chartData = dayRows.map((r) => ({
    time: r.time,
    'Violation risk': r.violation_prob !== null ? r.violation_prob * 100 : null,
    'Ramp-shock risk': r.ramp_prob !== null ? r.ramp_prob * 100 : null,
  }))

  return (
    <SectionCard
      title="Risk through the day"
      subtitle="The chance, in each quarter hour, of frequency leaving its band or of demand lurching (a ramp shock). The ramp-shock signal is strong; the violation signal is weak but real."
      method="Ninety-six 15-minute slots, calibrated each day on the last 45 days so a stated 10% means about one such slot in ten sees the event."
    >
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Select
          id="risk-date-select"
          label="Day"
          value={activeDate}
          onChange={setSelectedDate}
          options={uniqueDates.map((d) => ({
            value: d,
            label: d === uniqueDates[0] ? `${fmtDateLong(d)} (latest)` : fmtDateLong(d),
          }))}
        />
        {!isLatest && (
          <button
            type="button"
            onClick={() => setSelectedDate(null)}
            className="rounded-lg bg-slate-700 px-3.5 py-2 text-sm font-medium text-slate-100 transition-colors hover:bg-slate-600/60"
          >
            Jump to latest
          </button>
        )}
      </div>

      <div className="grid gap-x-12 gap-y-6 lg:grid-cols-[minmax(0,1fr)_15rem]">
        <div className="h-80 min-w-0 lg:h-96">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="violGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#fb7185" stopOpacity={0.4} />
                  <stop offset="100%" stopColor="#fb7185" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="rampGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#5bb9cb" stopOpacity={0.4} />
                  <stop offset="100%" stopColor="#5bb9cb" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
              <XAxis
                dataKey="time"
                stroke="rgba(255,255,255,0.3)"
                tick={{ fill: '#bcc1bb', fontSize: 13 }}
                {...TIME_AXIS}
              />
              <YAxis
                stroke="rgba(255,255,255,0.3)"
                tick={{ fill: '#bcc1bb', fontSize: 13 }}
                tickFormatter={pctTick}
                width={40}
              />
              <Tooltip content={<ChartTooltip formatter={(v) => v.toFixed(1) + '%'} />} />
              <Legend {...LEGEND} />
              <Area
                type="monotone"
                dataKey="Violation risk"
                stroke="#fb7185"
                strokeWidth={2}
                fill="url(#violGrad)"
                isAnimationActive={false}
              />
              <Area
                type="monotone"
                dataKey="Ramp-shock risk"
                stroke="#5bb9cb"
                strokeWidth={2}
                fill="url(#rampGrad)"
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <Facts
          className="max-lg:grid max-lg:grid-cols-2 max-lg:gap-x-8"
          items={[
            {
              label: 'Highest ramp-shock risk',
              value: percent(rampProbs.length ? Math.max(...rampProbs) : null),
              sub: peakRamp ? `at ${peakRamp.time}` : null,
            },
            {
              label: 'Highest violation risk',
              value: percent(violProbs.length ? Math.max(...violProbs) : null),
              sub: peakViol ? `at ${peakViol.time}` : null,
            },
            {
              label: 'Average violation risk',
              value: percent(
                violProbs.length ? violProbs.reduce((a, b) => a + b, 0) / violProbs.length : null,
                2,
              ),
            },
            { label: 'Quarter hours covered', value: dayRows.length },
          ]}
        />
      </div>
    </SectionCard>
  )
}
