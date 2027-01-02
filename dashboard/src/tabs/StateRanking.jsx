/** Every state as one column, tallest first, in the same colours as the map. */
import { Empty } from '../components/ui'
import { REGION_NAMES } from '../lib/format'

const AXIS_SPLIT = 0.62 // share of the height above zero when values can be negative

function short(v, signed) {
  const sign = signed && v > 0 ? '+' : ''
  if (Math.abs(v) >= 10000) return `${sign}${Math.round(v / 1000)}k`
  if (Math.abs(v) >= 1000) return `${sign}${(v / 1000).toFixed(1)}k`
  if (signed || Math.abs(v) < 10) return `${sign}${v.toFixed(1)}`
  return `${sign}${Math.round(v)}`
}

function Column({ state, metric, scale, selected, onSelect }) {
  const value = state[metric.id]
  const signed = metric.kind === 'div'
  const up = signed ? AXIS_SPLIT : 1
  const room = value < 0 ? 1 - AXIS_SPLIT : up
  const size = Math.max(0.6, scale.frac(value) * (signed ? 0.8 : 0.9) * room * 100)
  const base = signed ? (1 - AXIS_SPLIT) * 100 : 0
  const place = value < 0 ? { top: `${up * 100}%` } : { bottom: `${base}%` }
  const label = value < 0 ? { top: `${up * 100 + size}%` } : { bottom: `${base + size}%` }
  return (
    <button
      type="button"
      onClick={() => onSelect(state.name)}
      aria-pressed={selected}
      title={`${state.name}, ${REGION_NAMES[state.region]} region: ${metric.fmt(value)}`}
      className={`group flex min-w-[2.6rem] flex-1 flex-col rounded-md px-[2px] transition-colors ${
        selected ? 'bg-white/10' : 'hover:bg-white/5'
      }`}
    >
      <span className="relative block h-56 w-full">
        <span
          className="absolute inset-x-0 rounded-sm"
          style={{ ...place, height: `${size}%`, background: scale.color(value) }}
        />
        <span
          className="absolute inset-x-0 py-0.5 text-center text-[13px] tabular-nums text-slate-100"
          style={label}
        >
          {short(value, signed)}
        </span>
      </span>
      <span
        className={`mx-auto mt-2 h-36 rotate-180 whitespace-nowrap text-right text-sm [writing-mode:vertical-rl] ${
          selected ? 'font-semibold text-slate-50' : 'text-slate-200'
        }`}
      >
        {state.name}
      </span>
    </button>
  )
}

export function StateSkyline({ states, metric, scale, selected, onSelect }) {
  const ranked = states
    .filter((e) => e[metric.id] !== null && e[metric.id] !== undefined)
    .sort((a, b) => b[metric.id] - a[metric.id])
  if (!ranked.length) return <Empty>No state in this region has a value for this metric.</Empty>
  const summed = metric.id === 'energyMu' || metric.id === 'shortageMu'
  const total = summed ? ranked.reduce((sum, e) => sum + e[metric.id], 0) : null
  return (
    <div>
      <p className="mb-3 text-base text-slate-200">
        {ranked.length} states and territories, highest first
        {total !== null ? `. Together: ${metric.fmt(total)}.` : '.'}
      </p>
      <div className="custom-scrollbar overflow-x-auto pb-2">
        <div className="flex gap-px">
          {ranked.map((e) => (
            <Column
              key={e.name}
              state={e}
              metric={metric}
              scale={scale}
              selected={selected === e.name}
              onSelect={onSelect}
            />
          ))}
        </div>
      </div>
    </div>
  )
}
