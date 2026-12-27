import { fmtNum } from '../lib/format'

// The latest day's 96 fifteen-minute demand readings (SCADA), beside the
// day's summary: the shape of the day, with its peak and low marked.

const slotTime = (i) =>
  `${String(Math.floor(i / 4)).padStart(2, '0')}:${String((i % 4) * 15).padStart(2, '0')}`

export default function DayCurve({ curve }) {
  const pts = curve.map((v, i) => [i, v]).filter(([, v]) => v !== null)
  if (pts.length < 48) return null
  const vals = pts.map(([, v]) => v)
  const hi = Math.max(...vals)
  const lo = Math.min(...vals)
  const iHi = curve.indexOf(hi)
  const iLo = curve.indexOf(lo)
  // Some headroom so the peak label never touches the top edge.
  const top = hi + (hi - lo) * 0.18
  const bottom = lo - (hi - lo) * 0.25
  const X = (i) => (i / 95) * 100
  const Y = (v) => ((top - v) / (top - bottom)) * 100
  const line = pts.map(([i, v], k) => `${k ? 'L' : 'M'}${X(i)} ${Y(v)}`).join(' ')
  const area = `${line} L${X(pts[pts.length - 1][0])} 100 L${X(pts[0][0])} 100 Z`

  return (
    <figure className="min-w-0">
      <div className="relative h-36 sm:h-40">
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          className="absolute inset-0 h-full w-full"
          aria-hidden="true"
        >
          <defs>
            <linearGradient id="day-curve-fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#38bdf8" stopOpacity="0.28" />
              <stop offset="1" stopColor="#38bdf8" stopOpacity="0" />
            </linearGradient>
          </defs>
          {[0.25, 0.5, 0.75].map((f) => (
            <line
              key={f}
              x1={f * 100}
              x2={f * 100}
              y1="0"
              y2="100"
              stroke="rgba(255,255,255,0.06)"
              vectorEffect="non-scaling-stroke"
            />
          ))}
          <path d={area} fill="url(#day-curve-fill)" />
          <path
            d={line}
            fill="none"
            stroke="#7dd3fc"
            strokeWidth="1.75"
            strokeLinejoin="round"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
        {[
          [iHi, hi, 'Peak', 'bg-sky-200'],
          [iLo, lo, 'Low', 'bg-slate-400'],
        ].map(([i, v, label, dot]) => (
          <div
            key={label}
            className="pointer-events-none absolute"
            style={{ left: `${X(i)}%`, top: `${Y(v)}%` }}
          >
            <span
              className={`absolute h-2 w-2 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-[#0d1016] ${dot}`}
            />
            <span
              className={`absolute whitespace-nowrap text-[11px] tabular-nums ${label === 'Peak' ? '-translate-y-[calc(100%+6px)] text-slate-200' : 'translate-y-[6px] text-slate-400'} ${
                X(i) > 70 ? '-translate-x-full' : X(i) < 30 ? '' : '-translate-x-1/2'
              }`}
            >
              {label} {slotTime(i)}, {fmtNum(v)} MW
            </span>
          </div>
        ))}
      </div>
      <div className="mt-1.5 flex justify-between text-[10px] tabular-nums text-slate-600">
        <span>00:00</span>
        <span>06:00</span>
        <span>12:00</span>
        <span>18:00</span>
        <span>24:00</span>
      </div>
      <figcaption className="mt-2 text-[11px] leading-snug text-slate-500">
        Demand through the day, every 15 minutes (SCADA). Its highest reading sits a little below
        the report's peak, which is measured more finely.
      </figcaption>
    </figure>
  )
}
