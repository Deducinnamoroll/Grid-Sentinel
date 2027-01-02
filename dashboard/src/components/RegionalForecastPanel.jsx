import { useMemo } from 'react'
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
} from 'recharts'
import { SectionCard, ChartTooltip, Empty } from './ui'
import { AXIS, GRID, LEGEND } from '../lib/chart'
import { fmtDateLong, fmtDayMonth, fmtNum, REGION_NAMES } from '../lib/format'
import { REGION_LIGHT } from '../lib/colors'

const REGIONS = ['NR', 'WR', 'SR', 'ER', 'NER']
// "10 Nov": the shared short format is month and year, which reads wrong for a single day.
const fmtDay = fmtDayMonth
// Backtest of the live recipe, 2024-01 to 2026-12, 1,063 forecasts per region
// (ML/Study1/area_results.json, from blend_eval.py --areas): model MAPE, and
// repeating the made day.
const BACKTEST = {
  NR: [2.96, 4.19],
  WR: [2.07, 3.33],
  SR: [2.95, 4.89],
  ER: [2.89, 3.9],
  NER: [3.89, 5.62],
}

const METHOD =
  'The same two-model average and holiday correction as the national forecast, trained ' +
  "separately for each region's daily peak, two days ahead, with the weather forecast for " +
  "that region's own states and half of its recent same-weekday bias taken out. In a 2024 " +
  'to 2026 backtest it clearly beat repeating the latest day in every region; the small ' +
  'North-Eastern grid is the hardest to call. Weather cut the error in all five regions, ' +
  'and averaging the two models (since 24 December 2026) cut it again in all five (median ' +
  '3.20% to 2.95%).'

// One region: what is expected, how well it has done, and the record.
function RegionForecast({ summary, rows, tall }) {
  const { k: region, latest, lastScored, mape, n } = summary
  const chart = rows.map((r) => ({
    date: r.target_date,
    '80% range': r.lower_mw != null && r.upper_mw != null ? [r.lower_mw, r.upper_mw] : null,
    Forecast: r.predicted_mw,
    Actual: r.actual_mw,
  }))
  const ranged = rows.filter((r) => r.actual_mw != null && r.lower_mw != null)
  const inside = ranged.filter((r) => r.actual_mw >= r.lower_mw && r.actual_mw <= r.upper_mw).length
  const miss = lastScored ? (lastScored.residual_mw / lastScored.actual_mw) * 100 : null
  const [model, naive] = BACKTEST[region]
  return (
    <div className="border-t border-slate-600/70 pt-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h3 className="font-display text-xl font-semibold text-slate-50">{REGION_NAMES[region]}</h3>
        <p className="text-[15px] text-slate-200">
          <span className="font-display text-xl font-semibold tabular-nums text-slate-50">
            {fmtNum(latest.predicted_mw)} MW
          </span>{' '}
          for {fmtDay(latest.target_date)}
        </p>
      </div>
      <div className={`mt-3 ${tall ? 'h-72' : 'h-60'}`}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={chart} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="date" {...AXIS} tickFormatter={fmtDay} minTickGap={40} />
            <YAxis
              {...AXIS}
              width={52}
              tickFormatter={(v) => Math.round(v / 1000) + 'k'}
              domain={['auto', 'auto']}
            />
            <Tooltip
              content={
                <ChartTooltip
                  formatter={(v) =>
                    v == null
                      ? 'N/A'
                      : Array.isArray(v)
                        ? `${fmtNum(v[0])} to ${fmtNum(v[1])} MW`
                        : fmtNum(v) + ' MW'
                  }
                />
              }
              labelFormatter={fmtDateLong}
            />
            <Legend {...LEGEND} />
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
              stroke={REGION_LIGHT[region]}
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
      <p className="mt-2 text-[15px] leading-relaxed text-slate-200">
        {mape !== null && `Average error ${mape.toFixed(2)}% over ${n} days. `}
        {miss !== null &&
          `Last checked ${fmtDay(lastScored.target_date)}: ${miss >= 0 ? '+' : ''}${miss.toFixed(1)}%. `}
        {ranged.length > 0 && `Inside the 80% range on ${inside} of ${ranged.length} days. `}
        Backtest {model.toFixed(2)}%, against {naive.toFixed(2)}% for repeating the latest day.
      </p>
    </div>
  )
}

export default function RegionalForecastPanel({ rows }) {
  const byRegion = useMemo(() => {
    const out = {}
    for (const k of REGIONS) out[k] = rows.filter((r) => r.region === k)
    return out
  }, [rows])

  if (!rows.length) {
    return (
      <SectionCard title="Regional peak forecast" accent="violet">
        <Empty>No regional forecasts logged yet.</Empty>
      </SectionCard>
    )
  }

  const summary = REGIONS.map((k) => {
    const all = byRegion[k]
    const scored = all.filter((r) => r.actual_mw !== null)
    const latest = all[all.length - 1]
    const lastScored = scored[scored.length - 1]
    const mape = scored.length
      ? (scored.reduce((a, r) => a + Math.abs(r.residual_mw / r.actual_mw), 0) / scored.length) *
        100
      : null
    return { k, latest, lastScored, mape, n: scored.length }
  })

  return (
    <SectionCard
      title="The same forecast for each region"
      subtitle="Each region's daily peak, two days ahead. The small North-Eastern grid is the hardest to call."
      method={METHOD}
    >
      <div className="grid gap-x-10 gap-y-10 md:grid-cols-2 xl:grid-cols-6">
        {summary.map((s, i) => (
          <div
            key={s.k}
            className={`min-w-0 ${i < 2 ? 'xl:col-span-3' : 'xl:col-span-2'} ${i === 4 ? 'md:col-span-2' : ''}`}
          >
            <RegionForecast summary={s} rows={byRegion[s.k]} tall={i < 2} />
          </div>
        ))}
      </div>
    </SectionCard>
  )
}
