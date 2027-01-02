/** Every scored forecast, day by day and by size of miss. */
import { useMemo } from 'react'
import {
  ComposedChart,
  Bar,
  Line,
  BarChart,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  ReferenceLine,
} from 'recharts'
import { SectionCard, ChartBox, Empty, ChartTooltip } from './ui'
import { AXIS, GRID, LEGEND } from '../lib/chart'
import { fmtDateShort, fmtDateLong, fmtDayMonth, pctTick } from '../lib/format'

const LOW = '#a99cf0' // the model guessed too low
const HIGH = '#5bb9cb' // the model guessed too high
const signed = (v) => `${v >= 0 ? '+' : ''}${v.toFixed(1)}%`

export default function ForecastAccuracy({ forecast }) {
  const rows = useMemo(() => {
    const done = forecast.filter((r) => r.actual_mw !== null && r.residual_mw !== null)
    const out = []
    for (let i = 0; i < done.length; i++) {
      const r = done[i]
      // residual = actual - predicted, so positive means the model under-forecast.
      const err = (r.residual_mw / r.actual_mw) * 100
      const win = done.slice(Math.max(0, i - 6), i + 1)
      const mape =
        (win.reduce((a, w) => a + Math.abs(w.residual_mw / w.actual_mw), 0) / win.length) * 100
      out.push({
        date: r.target_date,
        'Daily error': err,
        '7-day MAPE': win.length >= 7 ? mape : null,
      })
    }
    return out
  }, [forecast])

  if (!rows.length) {
    return (
      <SectionCard title="How close the forecast has come" accent="violet">
        <Empty>No forecasts with a known actual yet.</Empty>
      </SectionCard>
    )
  }

  const errs = rows.map((r) => r['Daily error'])
  const mean = errs.reduce((a, b) => a + b, 0) / errs.length
  const within2 = (errs.filter((e) => Math.abs(e) <= 2).length / errs.length) * 100
  const worst = rows.reduce((a, b) =>
    Math.abs(b['Daily error']) > Math.abs(a['Daily error']) ? b : a,
  )

  // Histogram of daily % error in 1-point bins, clipped at +/-8%.
  const bins = []
  for (let b = -8; b < 8; b++) bins.push({ bin: b, label: `${b}%`, count: 0 })
  errs.forEach((e) => {
    const b = Math.max(-8, Math.min(7, Math.floor(e)))
    bins[b + 8].count += 1
  })

  return (
    <SectionCard
      title="How close the forecast has come"
      subtitle="Every logged next-day forecast against the demand that came. Above zero the model guessed too low, below zero too high."
      accent="violet"
    >
      <p className="mb-6 max-w-4xl text-lg leading-relaxed text-slate-100">
        {rows.length} forecasts scored, {fmtDateShort(rows[0].date)} to{' '}
        {fmtDateShort(rows[rows.length - 1].date)}. <strong>{within2.toFixed(0)}%</strong> landed
        within 2% of the demand that came. On average the model{' '}
        {mean >= 0 ? 'guessed low' : 'guessed high'} by{' '}
        <strong>{Math.abs(mean).toFixed(2)}%</strong>. Its worst miss was{' '}
        <strong>{signed(worst['Daily error'])}</strong> on {fmtDateLong(worst.date)}.
      </p>
      <div className="grid gap-y-8 lg:grid-cols-[minmax(0,1fr)_16rem]">
        <ChartBox title="Error each day, and the average size of the last seven">
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={rows} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid {...GRID} />
                <XAxis dataKey="date" {...AXIS} tickFormatter={fmtDayMonth} minTickGap={40} />
                <YAxis
                  {...AXIS}
                  tickFormatter={pctTick}
                  width={40}
                  domain={[-8, 8]}
                  ticks={[-8, -4, 0, 4, 8]}
                  allowDataOverflow
                />
                <ReferenceLine y={0} stroke="rgba(255,255,255,0.3)" />
                <Tooltip
                  content={
                    <ChartTooltip formatter={(v) => (v === null ? 'N/A' : v.toFixed(2) + '%')} />
                  }
                  labelFormatter={fmtDateLong}
                  cursor={{ fill: 'rgba(255,255,255,0.04)' }}
                />
                <Legend {...LEGEND} />
                <Bar dataKey="Daily error" fill={LOW} isAnimationActive={false}>
                  {rows.map((r, i) => (
                    <Cell key={i} fill={r['Daily error'] >= 0 ? LOW : HIGH} />
                  ))}
                </Bar>
                <Line
                  type="monotone"
                  dataKey="7-day MAPE"
                  stroke="#f8fafc"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </ChartBox>
        <ChartBox title="Days at each size of miss">
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={[...bins].reverse()}
                layout="vertical"
                barCategoryGap={1}
                margin={{ top: 8, right: 34, left: 0, bottom: 62 }}
              >
                <XAxis type="number" hide />
                <YAxis type="category" dataKey="label" {...AXIS} interval={1} width={44} />
                <Tooltip
                  content={<ChartTooltip formatter={(v) => `${v} days`} />}
                  labelFormatter={(l) => `${l} to ${parseInt(l, 10) + 1}%`}
                  cursor={{ fill: 'rgba(255,255,255,0.05)' }}
                />
                <Bar
                  dataKey="count"
                  name="Days"
                  isAnimationActive={false}
                  label={{
                    position: 'right',
                    fill: '#d3d6d0',
                    fontSize: 13,
                    formatter: (v) => v || '',
                  }}
                >
                  {[...bins].reverse().map((b) => (
                    <Cell key={b.bin} fill={b.bin >= 0 ? LOW : HIGH} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartBox>
      </div>
      <p className="mt-4 text-sm text-slate-300">
        Error is (actual minus predicted) / actual. Both charts stop at plus or minus 8%; a larger
        miss counts in the end bar.
      </p>
    </SectionCard>
  )
}
