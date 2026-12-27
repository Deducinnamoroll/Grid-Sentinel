import { useMemo } from 'react'
import {
  ComposedChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  ReferenceArea,
} from 'recharts'
import { SectionCard, ChartBox, ChartTooltip } from './ui'
import { AXIS, GRID, LEGEND } from '../lib/chart'
import { zipColumns } from '../lib/data'
import { fmtMonth, fmtNum } from '../lib/format'

// From ML/Study3/shortage_drivers.py (run 23 Dec 2026). Effect of a one
// standard deviation rise in each driver on energy not served, as % change,
// with the 90% bootstrap interval. Rerun the script and update these together.
const MONTHLY = {
  label: 'Month to month',
  sub: '39 months, May 2023 to Oct 2026',
  rows: [
    { name: 'Coal stock', sd: '4.9 days', eff: -48.6, lo: -60.1, hi: -37.2 },
    { name: 'Hydro storage', sd: '22 points of full', eff: -26.8, lo: -41.6, hi: -10.9 },
    { name: 'Demand pressure', sd: '', eff: 19.7, lo: -0.8, hi: 56.2 },
    { name: 'Heat', sd: '', eff: -3.7, lo: -22.6, hi: 21.0 },
    { name: 'Forced outages', sd: '', eff: -2.5, lo: -15.5, hi: 20.1 },
  ],
}
const DAILY = {
  label: 'Day to day, within the month',
  sub: '2,305 days, Jul 2019 to Dec 2026',
  rows: [
    { name: 'Demand pressure', sd: '3.6% of the year’s peak', eff: 43.8, lo: 36.1, hi: 52.5 },
    { name: 'Forced outages', sd: '4.1 GW', eff: 16.9, lo: 11.6, hi: 22.0 },
    { name: 'Heat', sd: '0.7 cooling degree-days', eff: 15.3, lo: 9.4, hi: 20.4 },
    { name: 'Hydro storage', sd: '', eff: 4.2, lo: 0.4, hi: 8.5 },
  ],
}
const LOW_COAL = 12

function EffectRows({ group, min, max }) {
  const x = (v) => ((v - min) / (max - min)) * 100
  return (
    <div>
      <p className="text-sm font-medium text-slate-200">{group.label}</p>
      <p className="text-[11px] text-slate-500">{group.sub}</p>
      <ul className="mt-3 space-y-2.5">
        {group.rows.map((r) => {
          const clear = r.lo > 0 || r.hi < 0
          const tone = !clear ? 'bg-slate-500' : r.eff < 0 ? 'bg-amber-300' : 'bg-rose-400'
          return (
            <li
              key={r.name}
              className="grid grid-cols-[minmax(0,8.5rem)_1fr_3.5rem] items-center gap-3 text-xs"
            >
              <span className={clear ? 'text-slate-200' : 'text-slate-500'}>
                {r.name}
                {r.sd && <span className="block text-[10px] text-slate-500">per {r.sd}</span>}
              </span>
              <span className="relative h-4" aria-hidden="true">
                <span
                  className="absolute inset-y-0 w-px bg-white/20"
                  style={{ left: `${x(0)}%` }}
                />
                <span
                  className={`absolute top-1/2 h-[3px] -translate-y-1/2 rounded-full ${tone} opacity-40`}
                  style={{ left: `${x(r.lo)}%`, width: `${x(r.hi) - x(r.lo)}%` }}
                />
                <span
                  className={`absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full ${tone}`}
                  style={{ left: `${x(r.eff)}%` }}
                />
              </span>
              <span
                className={`text-right tabular-nums ${clear ? 'text-slate-200' : 'text-slate-500'}`}
              >
                {r.eff > 0 ? '+' : ''}
                {r.eff.toFixed(0)}%
              </span>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export default function ShortageDrivers({ coal }) {
  const rows = useMemo(
    () =>
      zipColumns(coal).map((r) => ({
        label: fmtMonth(r.month),
        'Energy not served': r.shortage,
        'Coal stock': r.coalDays,
      })),
    [coal],
  )
  const low = rows.filter((r) => r['Coal stock'] !== null && r['Coal stock'] < LOW_COAL)
  const lowMean =
    low.reduce((a, r) => a + (r['Energy not served'] || 0), 0) / Math.max(low.length, 1)

  return (
    <SectionCard
      title="What goes with unserved energy"
      subtitle="When the power stations' coal piles run down, demand goes unmet. Coal stock is the clearest of the slow drivers; from one day to the next, it is demand pressure, heat and plant breakdowns."
      accent="rose"
    >
      <ChartBox
        title="Energy not served (MU/day) and coal stock at power stations (days of burn)"
        note={`shaded: under ${LOW_COAL} days of coal; ${low.length} such months averaged ${fmtNum(lowMean, 1)} MU/day`}
      >
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={rows} margin={{ top: 8, right: 4, left: 0, bottom: 0 }}>
              <CartesianGrid {...GRID} />
              <XAxis dataKey="label" {...AXIS} minTickGap={24} />
              <YAxis yAxisId="s" {...AXIS} width={36} />
              <YAxis
                yAxisId="c"
                orientation="right"
                {...AXIS}
                width={30}
                domain={[0, 30]}
                reversed
              />
              <ReferenceArea yAxisId="c" y1={0} y2={LOW_COAL} fill="#fbbf24" fillOpacity={0.06} />
              <Tooltip
                content={
                  <ChartTooltip
                    formatter={(v, n) =>
                      v === null
                        ? 'N/A'
                        : n === 'Coal stock'
                          ? `${fmtNum(v, 1)} days`
                          : `${fmtNum(v, 1)} MU/day`
                    }
                  />
                }
                cursor={{ fill: 'rgba(255,255,255,0.04)' }}
              />
              <Legend {...LEGEND} />
              <Bar
                yAxisId="s"
                dataKey="Energy not served"
                fill="#fb7185"
                fillOpacity={0.75}
                isAnimationActive={false}
              />
              <Line
                yAxisId="c"
                dataKey="Coal stock"
                stroke="#fbbf24"
                strokeWidth={2}
                dot={false}
                connectNulls={false}
                isAnimationActive={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </ChartBox>
      <p className="mt-2 text-[11px] text-slate-500">
        Coal axis on the right runs downward, so a falling pile rises toward the bars. Months CEA
        did not publish are gaps.
      </p>

      <div className="mt-6 grid gap-8 md:grid-cols-2">
        <EffectRows group={MONTHLY} min={-65} max={60} />
        <EffectRows group={DAILY} min={-65} max={60} />
      </div>
      <p className="mt-5 max-w-3xl text-xs leading-relaxed text-slate-500">
        Change in energy not served for a one standard deviation rise in each driver, with its 90%
        interval; grey where the interval crosses zero. Month to month uses CEA&rsquo;s monthly coal
        statement; day to day compares each day with the rest of its month, so slow movers like coal
        stock drop out. Demand pressure is the day&rsquo;s peak as a share of the highest peak of
        the past year. This is association, not cause: some shortage is load shed by choice, when
        power is dear or a distribution company cannot pay, and none of these data show that.
      </p>
    </SectionCard>
  )
}
