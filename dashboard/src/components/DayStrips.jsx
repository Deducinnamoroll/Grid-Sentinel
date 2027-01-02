import { SOURCE } from '../lib/sources'
import { maxOf, xOf } from '../lib/daySky'

const SAFE_LOW = 49.9
const SAFE_HIGH = 50.05
const BAR_WIDTH = 0.7

const isSafe = (hz) => hz >= SAFE_LOW && hz <= SAFE_HIGH

function Cursor({ slot }) {
  return (
    <line
      x1={xOf(slot)}
      x2={xOf(slot)}
      y1="0"
      y2="100"
      className="stroke-slate-50"
      strokeOpacity="0.55"
      vectorEffect="non-scaling-stroke"
    />
  )
}

function Strip({ title, note, children, height = 'h-20' }) {
  return (
    <div className="mt-6">
      <div className="mb-1.5 flex flex-wrap gap-x-4 text-[15px]">
        <h3 className="font-semibold text-slate-100">{title}</h3>
        <p className="text-slate-300">{note}</p>
      </div>
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        className={`block w-full ${height}`}
        aria-hidden="true"
      >
        {children}
      </svg>
    </div>
  )
}

// Each bar is how far frequency sat from 50 Hz in that quarter hour.
export function FrequencyStrip({ freq, slot }) {
  const reach = Math.max(0.2, maxOf(freq.map((v) => (v === null ? null : Math.abs(v - 50)))))
  const y = (hz) => 50 - ((hz - 50) / reach) * 48
  return (
    <Strip
      title="Frequency"
      note="Distance from 50 Hz. The shaded band is normal, 49.9 to 50.05 Hz; orange bars are outside it."
    >
      <rect
        x="0"
        width="100"
        y={y(SAFE_HIGH)}
        height={y(SAFE_LOW) - y(SAFE_HIGH)}
        className="fill-slate-50"
        fillOpacity="0.09"
      />
      {freq.map((hz, i) =>
        hz === null ? null : (
          <rect
            key={i}
            x={Math.min(100 - BAR_WIDTH, Math.max(0, xOf(i) - BAR_WIDTH / 2))}
            width={BAR_WIDTH}
            y={Math.min(50, y(hz))}
            height={Math.max(1, Math.abs(y(hz) - 50))}
            fill={isSafe(hz) ? SOURCE.wind : '#f0794b'}
          />
        ),
      )}
      <Cursor slot={slot} />
    </Strip>
  )
}

// Charging is drawn below the line so the two directions read apart.
export function StorageStrip({ charging, discharging, slot }) {
  const top = Math.max(1, maxOf([...(charging || []), ...(discharging || [])]))
  const bars = (values, color, up) =>
    (values || []).map((v, i) => {
      const h = ((v ?? 0) / top) * 48
      return (
        <rect
          key={`${color}${i}`}
          x={Math.min(100 - BAR_WIDTH, Math.max(0, xOf(i) - BAR_WIDTH / 2))}
          width={BAR_WIDTH}
          y={up ? 50 - h : 50}
          height={h}
          fill={color}
        />
      )
    })
  return (
    <Strip
      title="Storage"
      note="Pumped hydro and batteries: giving power back above the line, charging below it."
      height="h-16"
    >
      {bars(discharging, SOURCE.storage, true)}
      {bars(charging, SOURCE.hydro, false)}
      <line
        x1="0"
        x2="100"
        y1="50"
        y2="50"
        className="stroke-slate-500"
        vectorEffect="non-scaling-stroke"
      />
      <Cursor slot={slot} />
    </Strip>
  )
}
