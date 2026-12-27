import { SectionCard } from './ui'
import { fmtDateLong, fmtDateShort, fmtNum } from '../lib/format'

// Records from Pipeline/dashboard_insights.py build_records: each metric's
// all-time daily high, where the latest day ranks, and every day the record
// was broken, drawn as a rising step line.

const DIGITS = { MW: 0, MU: 1, '%': 1 }

function fmtValue(v, unit) {
  if (v === null || v === undefined) return 'N/A'
  return unit === '%' ? `${fmtNum(v, 1)}%` : `${fmtNum(v, DIGITS[unit] ?? 0)} ${unit}`
}

function ordinal(n) {
  const s = n % 100 >= 11 && n % 100 <= 13 ? 'th' : { 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th'
  return `${fmtNum(n)}${s}`
}

const toDay = (d) => Date.parse(d + 'T00:00:00Z') / 86400000

// The record's history as a step line from the first day to the latest, with
// the latest day's value as a dot at the right edge.
function RecordSteps({ steps, latest, asOf, color }) {
  const x0 = toDay(steps.date[0])
  const x1 = toDay(asOf)
  const vals = steps.value
  const lo = Math.min(vals[0], latest ?? vals[0])
  const hi = vals[vals.length - 1]
  const X = (d) => ((toDay(d) - x0) / Math.max(1, x1 - x0)) * 100
  const Y = (v) => 100 - ((v - lo) / Math.max(1e-9, hi - lo)) * 100
  let path = `M0 ${Y(vals[0])}`
  for (let i = 1; i < vals.length; i++) path += ` H${X(steps.date[i])} V${Y(vals[i])}`
  path += ' H100'
  const dotY = latest === null || latest === undefined ? null : Y(latest)
  return (
    <div className="relative h-14 w-full" aria-hidden="true">
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        className="absolute inset-0 h-full w-full overflow-visible"
      >
        <path d={`${path} V100 H0 Z`} fill={color} fillOpacity="0.08" />
        <path
          d={path}
          fill="none"
          stroke={color}
          strokeWidth="1.5"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
      {dotY !== null && (
        <span
          className="absolute h-2 w-2 -translate-x-1/2 -translate-y-1/2 rounded-full border border-[#0d1016] bg-slate-100"
          style={{ left: '100%', top: `${dotY}%` }}
        />
      )}
      <span className="absolute -bottom-4 left-0 text-[10px] text-slate-600">
        {fmtDateShort(steps.date[0])}
      </span>
      <span className="absolute -bottom-4 right-0 text-[10px] text-slate-600">
        {fmtDateShort(asOf)}
      </span>
    </div>
  )
}

function RecordRow({ r, asOf }) {
  const color = r.worse ? '#fb7185' : '#fbbf24'
  const isToday = r.date === asOf
  const latestText =
    r.rank === null
      ? 'not reported on the latest day'
      : r.rank === 1
        ? 'the latest day set this record'
        : `${ordinal(r.rank)} ${r.worse ? 'worst' : 'highest'} of ${fmtNum(r.days)} days`
  return (
    <li className="grid grid-cols-2 gap-x-6 gap-y-3 border-t border-white/[0.06] py-5 first:border-t-0 first:pt-0 last:pb-0 sm:grid-cols-[minmax(0,15rem)_minmax(0,1fr)_minmax(0,11rem)] sm:items-center">
      <div>
        <div className="text-sm text-slate-400">{r.label}</div>
        <div
          className="mt-1 text-xl font-semibold sm:text-2xl tabular-nums tracking-tight"
          style={{ color }}
        >
          {fmtValue(r.value, r.unit)}
        </div>
        <div className="mt-0.5 text-xs text-slate-500">
          {fmtDateLong(r.date)}
          {isToday && <span className="text-slate-300"> (latest day)</span>}
        </div>
      </div>
      <div className="col-span-2 pb-4 pr-1 sm:order-none sm:col-span-1 max-sm:order-last">
        <RecordSteps steps={r.steps} latest={r.latest} asOf={asOf} color={color} />
      </div>
      <div className="self-end text-sm sm:self-auto">
        <div className="text-slate-500">Latest day</div>
        <div className="mt-0.5 font-medium tabular-nums text-slate-100">
          {fmtValue(r.latest, r.unit)}
        </div>
        <div className="mt-0.5 text-xs text-slate-500">{latestText}</div>
      </div>
    </li>
  )
}

export default function RecordsBoard({ records, asOf }) {
  if (!records?.length) return null
  const good = records.filter((r) => !r.worse)
  const bad = records.filter((r) => r.worse)
  return (
    <SectionCard
      title="Records"
      subtitle="The highest daily figure since 2019 for each measure. Each line rises on the days the record was broken; the dot is the latest day."
      accent="amber"
    >
      <ul>
        {good.map((r) => (
          <RecordRow key={r.id} r={r} asOf={asOf} />
        ))}
      </ul>
      {bad.length > 0 && (
        <>
          <h3 className="mt-10 text-sm font-semibold text-slate-200">The worst days</h3>
          <p className="mt-1 text-sm text-slate-500">
            Records nobody wants: the most demand left unserved, and the most time with frequency
            outside 49.9 to 50.05 Hz.
          </p>
          <ul className="mt-5">
            {bad.map((r) => (
              <RecordRow key={r.id} r={r} asOf={asOf} />
            ))}
          </ul>
        </>
      )}
    </SectionCard>
  )
}
