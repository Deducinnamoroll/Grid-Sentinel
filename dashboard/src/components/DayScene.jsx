import { useMemo, useState } from 'react'
import { Empty, Method } from './ui'
import { FrequencyStrip, StorageStrip } from './DayStrips'
import { DAY_SOURCES, SOURCE } from '../lib/sources'
import { shiftDay, useDay } from '../lib/days'
import {
  SLOTS,
  labelSpot,
  linePath,
  maxOf,
  minOf,
  skyGradient,
  stackBands,
  xOf,
} from '../lib/daySky'
import { fmtDateLong, fmtNum } from '../lib/format'

const HOURS = [0, 3, 6, 9, 12, 15, 18, 21]
// Only the bands thick enough to hold their own name are labelled in place.
const LABELLED = ['thermal', 'hydro', 'solar']
const LABEL_INK = { thermal: '#f6f3ec', hydro: '#f6f3ec', solar: '#3a2a08' }
const NOTE =
  'Demand met includes storage charging: pumped hydro plants pumping water uphill and batteries ' +
  'charging, mostly at midday on solar power, to give it back in the evening. Generation, which ' +
  'includes storage discharge, runs a little above demand met; the gap is transmission losses and ' +
  'power used inside the plants, with a small part traded with neighbouring countries. NLDC has ' +
  'reported storage discharge since 6 May 2026 and charging since 1 June 2026. Frequency drops ' +
  'when load runs ahead of generation and rises when it falls behind. The highest 15-minute ' +
  "reading sits a little below the daily report's peak, which is measured more finely."

function describe(day, slots) {
  const sources = DAY_SOURCES.filter((s) => !s.optional || day[s.key])
  const totals = Array.from({ length: SLOTS }, (_, i) =>
    sources.reduce((sum, s) => sum + Math.max(0, day[s.key][i] ?? 0), 0),
  )
  const peak = maxOf(day.demand)
  const low = minOf(day.demand)
  const ceiling = Math.max(peak, ...totals) * 1.12
  const yOf = (mw) => 100 - (mw / ceiling) * 100
  return {
    yOf,
    peak,
    low,
    peakSlot: day.demand.indexOf(peak),
    lowAt: slots[day.demand.indexOf(low)],
    solarMax: maxOf(day.solar),
    freqLow: minOf(day.freq),
    freqHigh: maxOf(day.freq),
    bands: stackBands(day, sources, yOf),
    demandPath: linePath(day.demand, yOf),
    sky: skyGradient(day.solar),
  }
}

function DayPicker({ date, index, onChange }) {
  const go = (n) => {
    const d = shiftDay(date, n)
    onChange(d < index.first ? index.first : d > index.last ? index.last : d)
  }
  const button =
    'rounded-lg bg-slate-700 px-3.5 py-2 text-sm font-medium text-slate-100 transition-colors hover:bg-slate-600/60 disabled:text-slate-500'
  return (
    <div className="flex flex-wrap items-center gap-2">
      <button
        type="button"
        className={button}
        onClick={() => go(-1)}
        disabled={date <= index.first}
        aria-label="Previous day"
      >
        Previous
      </button>
      <input
        type="date"
        aria-label="Day to show"
        value={date}
        min={index.first}
        max={index.last}
        onChange={(e) => {
          const d = e.target.value
          if (d >= index.first && d <= index.last) onChange(d)
        }}
        className="rounded-lg bg-slate-700 px-3 py-[7px] text-sm text-slate-100 [color-scheme:dark]"
      />
      <button
        type="button"
        className={button}
        onClick={() => go(1)}
        disabled={date >= index.last}
        aria-label="Next day"
      >
        Next
      </button>
    </div>
  )
}

function SkyChart({ day, view, slots, slot, onSlot }) {
  const pick = (e) => {
    const box = e.currentTarget.getBoundingClientRect()
    const at = Math.round(((e.clientX - box.left) / box.width) * (SLOTS - 1))
    onSlot(Math.max(0, Math.min(SLOTS - 1, at)))
  }
  const onKeyDown = (e) => {
    const step = { ArrowLeft: -1, ArrowRight: 1, PageDown: -12, PageUp: 12 }[e.key]
    if (!step) return
    e.preventDefault()
    onSlot(Math.max(0, Math.min(SLOTS - 1, slot + step)))
  }
  const demand = day.demand[slot]
  return (
    <div
      role="slider"
      tabIndex={0}
      aria-label="Time of day. Use the arrow keys to read each quarter hour."
      aria-valuemin={0}
      aria-valuemax={SLOTS - 1}
      aria-valuenow={slot}
      aria-valuetext={`${slots[slot]}, demand ${demand === null ? 'not reported' : `${fmtNum(demand)} MW`}`}
      onPointerMove={pick}
      onPointerDown={pick}
      onPointerLeave={(e) => e.pointerType === 'mouse' && onSlot(null)}
      onKeyDown={onKeyDown}
      className="absolute inset-0 cursor-crosshair touch-pan-y"
    >
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        className="absolute inset-0 h-full w-full"
        aria-hidden="true"
      >
        <defs>
          <linearGradient id="coal-seam" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor={SOURCE.coal} />
            <stop offset="1" stopColor="#3b3433" />
          </linearGradient>
        </defs>
        {view.bands.map((b) => (
          <path key={b.key} d={b.path} fill={b.key === 'thermal' ? 'url(#coal-seam)' : b.color} />
        ))}
        <path
          d={view.demandPath}
          fill="none"
          stroke="#fffdf7"
          strokeWidth="2.5"
          strokeLinejoin="round"
          vectorEffect="non-scaling-stroke"
        />
        <line
          x1={xOf(slot)}
          x2={xOf(slot)}
          y1={demand === null ? 0 : view.yOf(demand)}
          y2="100"
          stroke="#fffdf7"
          strokeOpacity="0.7"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
      {view.bands
        .filter((b) => LABELLED.includes(b.key))
        .map((b) => {
          const spot = labelSpot(b)
          return (
            <span
              key={b.key}
              className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 whitespace-nowrap text-sm font-semibold"
              style={{
                left: `${xOf(spot.slot)}%`,
                top: `${view.yOf(spot.mid)}%`,
                color: LABEL_INK[b.key],
              }}
            >
              {b.label}
            </span>
          )
        })}
      {demand !== null && (
        <span
          className="pointer-events-none absolute h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-ground bg-slate-50"
          style={{ left: `${xOf(slot)}%`, top: `${view.yOf(demand)}%` }}
        />
      )}
    </div>
  )
}

// The key under the chart doubles as its readout for the chosen quarter hour.
function Readout({ day, view, time, slot }) {
  const mw = (v) => (v === null || v === undefined ? 'N/A' : fmtNum(v))
  const hz = day.freq[slot]
  const items = [
    { label: 'Time', value: time },
    { label: 'Demand', color: '#fffdf7', value: mw(day.demand[slot]) },
    ...[...view.bands]
      .reverse()
      .map((b) => ({ label: b.label, color: b.color, value: mw(day[b.key][slot]) })),
    { label: 'Frequency', value: hz === null ? 'N/A' : `${hz.toFixed(2)} Hz` },
  ]
  return (
    <dl className="mt-5 grid grid-cols-3 gap-x-4 gap-y-4 border-y border-slate-600/70 py-4 sm:grid-cols-4 lg:grid-cols-6 xl:grid-cols-[repeat(9,minmax(0,1fr))_1.35fr_5.5rem]">
      {items.map((it) => (
        <div key={it.label} className="min-w-0">
          <dt className="flex items-center gap-1.5 whitespace-nowrap text-sm text-slate-300">
            {it.color && (
              <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: it.color }} />
            )}
            {it.label}
          </dt>
          <dd className="mt-0.5 text-lg font-semibold tabular-nums text-slate-50">{it.value}</dd>
        </div>
      ))}
    </dl>
  )
}

function Headline({ date, view, peakAt }) {
  return (
    <div className="max-w-5xl">
      <h2 className="font-display text-[clamp(1.9rem,2.9vw,3.25rem)] font-semibold leading-[1.06] text-slate-50">
        Demand reached {fmtNum(view.peak)} MW at {peakAt}
      </h2>
      <p className="mt-2 text-base leading-relaxed text-slate-200">
        {fmtDateLong(date)}. The lowest was {fmtNum(view.low)} MW at {view.lowAt}, solar reached{' '}
        {fmtNum(view.solarMax)} MW, and frequency ran from {view.freqLow.toFixed(2)} to{' '}
        {view.freqHigh.toFixed(2)} Hz. Point at the chart to read any quarter hour, in MW.
      </p>
    </div>
  )
}

function Hours() {
  return (
    <div className="relative mt-2 h-5 text-sm tabular-nums text-slate-300" aria-hidden="true">
      {HOURS.map((h) => (
        <span
          key={h}
          className={`absolute ${h ? '-translate-x-1/2' : ''} ${h % 6 ? 'max-sm:hidden' : ''}`}
          style={{ left: `${xOf(h * 4)}%` }}
        >
          {String(h).padStart(2, '0')}:00
        </span>
      ))}
    </div>
  )
}

const CARD = 'stage-day rounded-xl p-5 sm:p-8'

export default function DayScene({ index }) {
  const [date, setDate] = useState(index.last)
  const [picked, setPicked] = useState(null)
  const { day, slots, error } = useDay(date)
  const view = useMemo(() => (day ? describe(day, slots) : null), [day, slots])
  const slot = picked ?? view?.peakSlot ?? 0
  const picker = <DayPicker date={date} index={index} onChange={setDate} />

  if (!view) {
    return (
      <section className={CARD} aria-label="A day on the grid">
        {picker}
        <div className="mt-5">
          {error && <Empty>Couldn't load this month ({error}).</Empty>}
          {!error && day === null && (
            <Empty>No SCADA data for this day (the report was missing or too broken to use).</Empty>
          )}
          {!error && day === undefined && <div className="skeleton h-[30rem] rounded-xl" />}
        </div>
      </section>
    )
  }

  return (
    <section className={CARD} aria-label="A day on the grid">
      <div className="flex flex-wrap items-start justify-between gap-x-10 gap-y-4">
        <Headline date={date} view={view} peakAt={slots[view.peakSlot]} />
        {picker}
      </div>
      <div
        className="relative mt-6 h-[19rem] overflow-hidden rounded-md sm:h-[24rem] xl:h-[29rem]"
        style={{ background: view.sky }}
      >
        <SkyChart day={day} view={view} slots={slots} slot={slot} onSlot={setPicked} />
      </div>
      <Hours />
      <Readout day={day} view={view} time={slots[slot]} slot={slot} />
      <FrequencyStrip freq={day.freq} slot={slot} />
      {(day.storageIn || day.storageOut) && (
        <StorageStrip charging={day.storageIn} discharging={day.storageOut} slot={slot} />
      )}
      <Method label="How to read these figures">
        {NOTE} Every day since November 2024 is here, from NLDC's SCADA readings.
      </Method>
    </section>
  )
}
