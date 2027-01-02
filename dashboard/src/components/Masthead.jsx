import { fmtDateLong } from '../lib/format'

// NLDC publishes each day's report the next afternoon, and the pipeline runs
// that day. The data keeps the date it describes; the opening also shows
// the report's date so a reader can see the page is current (asked 2026-12-11).
function nextDay(date) {
  const d = new Date(date + 'T00:00:00Z')
  d.setUTCDate(d.getUTCDate() + 1)
  return d.toISOString().slice(0, 10)
}

// The three research eras, each named by what the reports started to carry.
const ERAS = [
  { year: '2019', label: 'Daily corridor flows' },
  { year: '2023', label: 'Cross-border exchange' },
  { year: '2024', label: 'Live 15-minute SCADA, ongoing' },
]

function Eras() {
  return (
    <ol className="mx-auto mt-7 grid max-w-4xl grid-cols-3" aria-label="Research eras">
      {ERAS.map((e) => (
        <li key={e.year} className="relative border-t-2 border-slate-50/40 px-2 pt-3">
          <span
            className="absolute -top-[7px] left-1/2 h-3 w-3 -translate-x-1/2 rounded-full bg-solar"
            aria-hidden="true"
          />
          <span className="block font-display text-xl font-semibold tabular-nums text-slate-50">
            {e.year}
          </span>
          <span className="block text-sm leading-snug text-slate-200">{e.label}</span>
        </li>
      ))}
    </ol>
  )
}

export default function Masthead({ asOfDate }) {
  return (
    <header className="px-5 pb-2 pt-5 sm:px-8 sm:pt-7 lg:px-10">
      <div className="opening rounded-2xl px-5 pb-8 pt-9 text-center sm:px-10 sm:pt-11">
        <p className="text-[15px] text-slate-200">India's national power grid, from NLDC reports</p>
        <h1
          translate="no"
          className="mt-2 font-display text-[clamp(2.7rem,9vw,6rem)] font-bold leading-none tracking-tight text-slate-50"
        >
          Grid-Sentinel
        </h1>
        <p className="mx-auto mt-4 max-w-3xl font-display text-xl font-medium leading-snug text-slate-50 sm:text-2xl">
          How close is the grid to its limits, and when?
        </p>
        <p className="mx-auto mt-2 max-w-3xl text-base leading-relaxed text-slate-200">
          Seven years of NLDC daily reports and live SCADA readings, cleaned into one record of
          demand, generation, flows and frequency.
        </p>
        <Eras />
        <p className="mt-6 min-h-[3.75rem] text-sm sm:min-h-[2.5rem] lg:min-h-0 text-slate-200">
          {asOfDate ? (
            <>
              Data through <strong className="font-semibold">{fmtDateLong(asOfDate)}</strong>,
              updated {fmtDateLong(nextDay(asOfDate))}. NLDC publishes each day's report the
              following afternoon.
            </>
          ) : (
            'Loading the latest report…'
          )}
        </p>
      </div>
    </header>
  )
}
