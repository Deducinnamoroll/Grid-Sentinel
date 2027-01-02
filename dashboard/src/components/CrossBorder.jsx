/** India's trade with each neighbour, one chart each on a shared scale. */
import { useMemo } from 'react'
import {
  BarChart,
  Bar,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts'
import { SectionCard, Empty, ChartTooltip } from './ui'
import { AXIS, GRID, DATE_AXIS } from '../lib/chart'
import { zipColumns } from '../lib/data'
import { fmtMonth, fmtNum, fmtDateLong } from '../lib/format'

const COUNTRIES = ['bhutan', 'nepal', 'bangladesh', 'myanmar']
const BOUGHT = '#5bb9cb'
const SOLD = '#ef9d55'
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1)
const signed = (v, digits) => `${v > 0 ? '+' : ''}${fmtNum(v, digits)}`

function monthlyNet(xbMonthly) {
  return zipColumns(xbMonthly).map((r) => {
    const row = { month: fmtMonth(r.month) }
    for (const c of COUNTRIES) {
      const bought = r[`import_${c}`]
      const sold = r[`export_${c}`]
      row[c] = bought === null && sold === null ? null : (bought || 0) - (sold || 0)
    }
    return row
  })
}

function Country({ id, rows, domain, latest }) {
  const steps = (domain[1] - domain[0]) / 20
  const ticks = Array.from({ length: steps + 1 }, (_, i) => domain[0] + i * 20)
  return (
    <div className="min-w-0">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h3 className="font-display text-xl font-semibold text-slate-50">{cap(id)}</h3>
        {latest && (
          <p className="text-[15px] tabular-nums text-slate-200">
            Latest day {signed(latest.net, 1)} MU
          </p>
        )}
      </div>
      <div className="mt-2 h-60">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={rows}
            barCategoryGap={1}
            margin={{ top: 8, right: 4, left: 0, bottom: 0 }}
          >
            <CartesianGrid {...GRID} />
            <XAxis dataKey="month" {...AXIS} {...DATE_AXIS} />
            <YAxis {...AXIS} width={38} domain={domain} ticks={ticks} />
            <ReferenceLine y={0} stroke="rgba(255,255,255,0.45)" />
            <Tooltip
              content={
                <ChartTooltip formatter={(v) => (v === null ? 'N/A' : `${signed(v, 2)} MU/day`)} />
              }
              cursor={{ fill: 'rgba(255,255,255,0.06)' }}
            />
            <Bar dataKey={id} name={cap(id)} isAnimationActive={false}>
              {rows.map((r) => (
                <Cell key={r.month} fill={r[id] >= 0 ? BOUGHT : SOLD} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

export default function CrossBorder({ xbMonthly, xbLatest }) {
  const rows = useMemo(() => monthlyNet(xbMonthly), [xbMonthly])
  const domain = useMemo(() => {
    const all = rows.flatMap((r) => COUNTRIES.map((c) => r[c] ?? 0))
    return [Math.floor(Math.min(...all) / 20) * 20, Math.ceil(Math.max(...all) / 20) * 20]
  }, [rows])
  const total = xbLatest ? xbLatest.items.reduce((a, i) => a + (i.net || 0), 0) : null

  return (
    <SectionCard
      title="Trade with the neighbours"
      subtitle="Average MU a day in each month since July 2023, when the reports started listing it. Every chart has the same scale."
    >
      <div className="mb-6 flex flex-wrap gap-x-7 gap-y-1 text-[15px] text-slate-200">
        <span className="inline-flex items-center gap-2">
          <span className="h-3 w-3 rounded-sm" style={{ background: BOUGHT }} />
          India bought, on balance
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="h-3 w-3 rounded-sm" style={{ background: SOLD }} />
          India sold, on balance
        </span>
        {xbLatest && (
          <span>
            All four on {fmtDateLong(xbLatest.date)}: {signed(total, 1)} MU
          </span>
        )}
      </div>
      {rows.length ? (
        <div className="grid gap-x-10 gap-y-8 sm:grid-cols-2 2xl:grid-cols-4">
          {COUNTRIES.map((c) => (
            <Country
              key={c}
              id={c}
              rows={rows}
              domain={domain}
              latest={xbLatest?.items.find((i) => i.key === c)}
            />
          ))}
        </div>
      ) : (
        <Empty>No cross-border data.</Empty>
      )}
      <p className="mt-6 max-w-4xl text-base leading-relaxed text-slate-200">
        Bhutan and Nepal swing with the monsoon: both sell surplus hydro to India from about June to
        November and buy from India in the dry months. Bangladesh buys a steady 17 to 24 MU a day
        all year.
      </p>
    </SectionCard>
  )
}
