import { memo, useMemo, useState } from 'react'
import { SectionCard, Pills } from './ui'
import { sequentialRamp, NO_DATA } from '../lib/colors'
import { fmtDateLong, fmtNum } from '../lib/format'

// Every day since 2019 as one thin stripe, a row per year, so seasons line up
// down the page: April heat, monsoon lulls, winter mornings. Values come from
// Pipeline/dashboard_insights.py build_stress_calendar.

const MEASURES = [
  {
    id: 'demandPct',
    label: 'Demand near its peak',
    tone: 'amber',
    ramp: 'amber',
    lo: 75,
    hi: 100,
    threshold: 97,
    scale: 'linear',
    desc: "Each day's peak demand as a share of that year's highest peak, so 2019 and 2026 read alike although the yearly peak grew by about half in between (1,82,610 MW to 2,70,820 MW). This year is measured against its highest peak so far.",
    fmt: (v) => `${fmtNum(v, 1)}% of the year's highest peak`,
    legend: ['75% or less', "100%, the year's peak"],
    count: 'days at 97% or more',
  },
  {
    id: 'outband',
    label: 'Frequency out of band',
    tone: 'violet',
    ramp: 'violet',
    lo: 10,
    hi: 45,
    threshold: 35,
    scale: 'linear',
    desc: 'Share of the day that grid frequency spent outside 49.9 to 50.05 Hz, the band the grid code asks operators to hold.',
    fmt: (v) => `${fmtNum(v, 1)}% of the day outside 49.9 to 50.05 Hz`,
    legend: ['10% or less', '45% or more'],
    count: 'days at 35% or more',
  },
  {
    id: 'shortage',
    label: 'Demand unserved',
    tone: 'rose',
    ramp: 'rose',
    lo: 0,
    hi: 60,
    threshold: 20,
    scale: 'sqrt',
    desc: 'Energy that demand needed but the grid could not supply that day (MU). Square-root colour scale, so small shortfalls still show.',
    fmt: (v) => `${fmtNum(v, 1)} MU unserved`,
    legend: ['none', '60 MU or more'],
    count: 'days at 20 MU or more',
  },
]

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
// Day-of-year on a leap-year calendar, so 1 March sits in the same column
// every year and 29 February is simply empty in other years.
const MONTH_START = [0, 31, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335]
const COLS = 366
const ROW = 14 // px per year row
const GAP = 4

function slot(date) {
  return MONTH_START[+date.slice(5, 7) - 1] + +date.slice(8, 10) - 1
}

const Stripes = memo(function Stripes({ days, years, measure }) {
  const ramp = sequentialRamp(measure.ramp)
  const t = (v) => {
    const x = Math.max(0, Math.min(1, (v - measure.lo) / (measure.hi - measure.lo)))
    return measure.scale === 'sqrt' ? Math.sqrt(x) : x
  }
  const y0 = years[0]
  return (
    <svg
      viewBox={`0 0 ${COLS} ${years.length * (ROW + GAP) - GAP}`}
      preserveAspectRatio="none"
      className="block h-full w-full"
      shapeRendering="crispEdges"
      aria-hidden="true"
    >
      {years.map((y, i) => (
        <rect key={y} x="0" y={i * (ROW + GAP)} width={COLS} height={ROW} fill={NO_DATA} />
      ))}
      {days.map((d) => {
        const v = d[measure.id]
        if (v === null) return null
        return (
          <rect
            key={d.date}
            x={slot(d.date)}
            y={(d.year - y0) * (ROW + GAP)}
            width="1.02"
            height={ROW}
            fill={ramp.color(t(v))}
          />
        )
      })}
    </svg>
  )
})

export default function StressCalendar({ calendar }) {
  const [measureId, setMeasureId] = useState('demandPct')
  const [hover, setHover] = useState(null)
  const measure = MEASURES.find((m) => m.id === measureId)

  const { days, years, byKey } = useMemo(() => {
    const days = calendar.date.map((date, i) => ({
      date,
      year: +date.slice(0, 4),
      demandPct: calendar.demandPct[i],
      outband: calendar.outband[i],
      shortage: calendar.shortage[i],
    }))
    const years = [...new Set(days.map((d) => d.year))]
    const byKey = new Map(days.map((d) => [`${d.year}-${slot(d.date)}`, d]))
    return { days, years, byKey }
  }, [calendar])

  const counts = useMemo(() => {
    const c = new Map(years.map((y) => [y, { n: 0, days: 0 }]))
    for (const d of days) {
      const v = d[measure.id]
      if (v === null) continue
      const a = c.get(d.year)
      a.days += 1
      if (v >= measure.threshold) a.n += 1
    }
    return c
  }, [days, years, measure])
  const maxCount = Math.max(1, ...[...counts.values()].map((c) => c.n))

  const onMove = (e) => {
    const r = e.currentTarget.getBoundingClientRect()
    const col = Math.floor(((e.clientX - r.left) / r.width) * COLS)
    const row = Math.floor(((e.clientY - r.top) / r.height) * years.length)
    setHover(byKey.get(`${years[row]}-${col}`) || null)
  }

  const ramp = sequentialRamp(measure.ramp)
  const height = years.length * (ROW + GAP) - GAP
  const last = days[days.length - 1]

  return (
    <SectionCard
      title="Stress calendar"
      subtitle="Every day since 2019, one thin stripe each, a row per year. Read down a column to compare the same days across years."
      accent="rose"
    >
      <Pills
        options={MEASURES}
        value={measureId}
        onChange={(id) => {
          setMeasureId(id)
          setHover(null)
        }}
      />
      <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-400">{measure.desc}</p>

      <div className="mt-6 grid grid-cols-[2.5rem_minmax(0,1fr)_4.5rem] gap-x-3 sm:grid-cols-[3rem_minmax(0,1fr)_7rem]">
        <div />
        <div className="relative h-4 text-[10px] text-slate-500">
          {MONTHS.map((m, i) => (
            <span
              key={m}
              className={`absolute top-0 ${i % 2 ? 'hidden sm:inline' : ''}`}
              style={{ left: `${(MONTH_START[i] / COLS) * 100}%` }}
            >
              {m}
            </span>
          ))}
        </div>
        <div className="text-right text-[10px] leading-tight text-slate-500">{measure.count}</div>

        <div
          className="flex flex-col text-right text-xs tabular-nums text-slate-400"
          style={{ height, gap: GAP }}
        >
          {years.map((y) => (
            <div key={y} className="flex items-center justify-end" style={{ height: ROW }}>
              {y}
            </div>
          ))}
        </div>
        <div
          className="relative cursor-crosshair"
          style={{ height }}
          onMouseMove={onMove}
          onMouseLeave={() => setHover(null)}
        >
          <Stripes days={days} years={years} measure={measure} />
          {MONTH_START.slice(1).map((s) => (
            <span
              key={s}
              className="pointer-events-none absolute inset-y-0 w-px bg-[#0d1016]/70"
              style={{ left: `${(s / COLS) * 100}%` }}
            />
          ))}
        </div>
        <div className="flex flex-col" style={{ height, gap: GAP }}>
          {years.map((y) => {
            const c = counts.get(y)
            return (
              <div
                key={y}
                className="flex items-center gap-2"
                style={{ height: ROW }}
                title={`${y}: ${c.n} of ${c.days} reported days`}
              >
                <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/[0.04]">
                  <div
                    className="h-full rounded-full"
                    style={{ width: `${(c.n / maxCount) * 100}%`, background: ramp.color(0.85) }}
                  />
                </div>
                <span className="w-7 text-right text-xs tabular-nums text-slate-300">{c.n}</span>
              </div>
            )
          })}
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <div className="flex items-center gap-2 text-[11px] text-slate-500">
          <span>{measure.legend[0]}</span>
          <span className="h-2 w-28 rounded-full" style={{ background: ramp.gradient }} />
          <span>{measure.legend[1]}</span>
          <span className="ml-3 inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-sm" style={{ background: NO_DATA }} /> no report
          </span>
        </div>
        <div className="min-h-[1.25rem] text-sm text-slate-300" aria-live="polite">
          {hover ? (
            <>
              <span className="text-slate-100">{fmtDateLong(hover.date)}</span>
              <span className="text-slate-400">
                : {hover[measure.id] === null ? 'no figure' : measure.fmt(hover[measure.id])}
              </span>
            </>
          ) : (
            <span className="text-slate-500">
              Point at a stripe for its day. Latest, {fmtDateLong(last.date)}:{' '}
              {last[measure.id] === null ? 'no figure' : measure.fmt(last[measure.id])}
            </span>
          )}
        </div>
      </div>
    </SectionCard>
  )
}
