import { fmtDateLong } from '../lib/format'

// NLDC publishes each day's report the next afternoon, and the pipeline runs
// that day. The data keeps the date it describes; the status bar also shows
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
  { year: '2024', label: 'Live 15-minute SCADA', now: true },
]

// A faint transmission grid behind the title, fading out toward the edges.
const GRID_BG = {
  backgroundImage:
    'linear-gradient(rgba(148,163,184,0.07) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.07) 1px, transparent 1px)',
  backgroundSize: '44px 44px',
  maskImage: 'radial-gradient(ellipse 70% 80% at 50% 0%, black 30%, transparent 75%)',
  WebkitMaskImage: 'radial-gradient(ellipse 70% 80% at 50% 0%, black 30%, transparent 75%)',
}

function Stat({ label, value, accent }) {
  return (
    <div className="flex min-w-0 flex-col items-center gap-0.5 px-5 py-3 sm:items-start sm:px-6">
      <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
        {label}
      </span>
      <span
        className={`flex items-center gap-2 text-sm font-semibold ${accent ? 'text-white' : 'text-slate-200'}`}
      >
        {accent && (
          <span className="relative flex h-2 w-2" aria-hidden="true">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400/60 motion-reduce:animate-none" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-400" />
          </span>
        )}
        {value}
      </span>
    </div>
  )
}

export default function Hero({ asOfDate }) {
  return (
    <section className="relative overflow-hidden rounded-3xl border border-white/[0.08] bg-[#0c111a]/90 px-6 pb-8 pt-10 text-center shadow-[0_30px_90px_-30px_rgba(56,189,248,0.35),0_10px_40px_-10px_rgba(0,0,0,0.7)] sm:px-12 sm:pb-10 sm:pt-14">
      <div className="pointer-events-none absolute inset-0" style={GRID_BG} />
      <div className="pointer-events-none absolute left-1/2 top-0 h-56 w-[38rem] max-w-full -translate-x-1/2 -translate-y-1/3 rounded-full bg-sky-500/20 blur-3xl" />
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-sky-300/70 to-transparent" />

      <div className="relative">
        <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-sky-300/80">
          India's national power grid, from NLDC reports
        </p>
        <h1 className="mt-3 bg-gradient-to-b from-white via-white to-slate-400 bg-clip-text whitespace-nowrap text-[clamp(2rem,10vw,3rem)] font-extrabold leading-tight tracking-tight text-transparent sm:text-6xl">
          Grid-Sentinel
        </h1>
        <p className="mx-auto mt-4 max-w-2xl text-[15px] leading-relaxed text-slate-400 sm:text-base">
          How close is the grid to its limits, and when? Seven years of NLDC daily reports and live
          SCADA readings, cleaned into one record of{' '}
          <span className="text-slate-200">demand, generation, flows and frequency</span>.
        </p>

        <ol
          className="mx-auto mt-8 grid max-w-xl grid-cols-3 text-center"
          aria-label="Research eras"
        >
          {ERAS.map((e, i) => (
            <li key={e.year} className="relative flex flex-col items-center">
              <div className="flex w-full items-center">
                <span
                  className={`h-px flex-1 ${i === 0 ? 'bg-transparent' : 'bg-gradient-to-r from-sky-400/20 to-sky-400/50'}`}
                />
                <span
                  className={`h-2.5 w-2.5 shrink-0 rounded-full border-2 ${
                    e.now
                      ? 'border-emerald-300 bg-emerald-400 ring-4 ring-emerald-400/15'
                      : 'border-sky-300/80 bg-[#0c111a]'
                  }`}
                />
                <span
                  className={`h-px flex-1 ${e.now ? 'bg-gradient-to-r from-emerald-400/60 to-transparent' : 'bg-gradient-to-r from-sky-400/50 to-sky-400/20'}`}
                />
              </div>
              <span className="mt-2.5 text-sm font-semibold tabular-nums text-slate-100">
                {e.year}
                {e.now && <span className="sr-only"> to now</span>}
              </span>
              <span
                className={`mt-0.5 px-1 text-xs leading-snug sm:px-2 ${e.now ? 'text-emerald-300/90' : 'text-slate-500'}`}
              >
                {e.label}
                {e.now && <span className="hidden text-emerald-300/60 sm:inline">, ongoing</span>}
              </span>
            </li>
          ))}
        </ol>

        <div
          className="mx-auto mt-8 inline-flex max-w-full flex-col divide-y divide-white/[0.07] overflow-hidden rounded-2xl border border-white/10 bg-white/[0.03] backdrop-blur sm:flex-row sm:divide-x sm:divide-y-0"
          title={
            asOfDate
              ? `NLDC published its report for ${fmtDateLong(asOfDate)} on ${fmtDateLong(nextDay(asOfDate))}`
              : undefined
          }
        >
          {asOfDate ? (
            <>
              <Stat label="Updated" value={fmtDateLong(nextDay(asOfDate))} accent />
              <Stat label="Data through" value={fmtDateLong(asOfDate)} />
            </>
          ) : (
            <Stat label="Status" value="Loading…" />
          )}
        </div>
        <p className="mt-3 text-[11px] text-slate-500">
          NLDC publishes each day's report the following afternoon.
        </p>
      </div>
    </section>
  )
}
