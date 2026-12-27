/** The ranked list of states. */
import { Empty } from '../components/ui'
import { REGION_NAMES } from '../lib/format'
import { REGION_COLORS } from '../lib/colors'

// Gold, silver, bronze for the top three.
const MEDALS = ['#fbbf24', '#cbd5e1', '#fb923c']

export function RankList({ states, metric, scale, selected, onSelect }) {
  const ranked = [...states]
    .filter((e) => e[metric.id] !== null && e[metric.id] !== undefined)
    .sort((a, b) => b[metric.id] - a[metric.id])
  const isDiv = metric.kind === 'div'
  const showTotal = metric.id === 'energyMu' || metric.id === 'shortageMu'
  const total = showTotal ? ranked.reduce((a, e) => a + e[metric.id], 0) : null

  return (
    <div className="flex flex-col rounded-2xl border border-white/8 bg-black/20">
      <div className="flex items-baseline justify-between gap-2 border-b border-white/6 px-4 py-3">
        <div className="text-xs font-medium uppercase tracking-wider text-slate-500">Ranking</div>
        <div className="text-[11px] tabular-nums text-slate-500">
          {ranked.length} states{total !== null ? ` · total ${metric.fmt(total)}` : ''}
        </div>
      </div>
      {ranked.length ? (
        <ol className="custom-scrollbar max-h-[520px] space-y-0.5 overflow-y-auto p-2">
          {ranked.map((e, i) => {
            const v = e[metric.id]
            const pct = Math.max(2, scale.frac(v) * 100)
            const isSel = selected === e.name
            const regionColor = REGION_COLORS[e.region]
            const valueClass = isDiv
              ? v >= 0
                ? 'text-sky-300'
                : 'text-rose-300'
              : 'text-slate-100'
            return (
              <li key={e.name}>
                <button
                  type="button"
                  onClick={() => onSelect(e.name)}
                  className={`flex w-full items-center gap-3 rounded-xl px-2.5 py-2 text-left transition ${
                    isSel ? 'bg-white/[0.07] ring-1 ring-white/15' : 'hover:bg-white/[0.04]'
                  }`}
                >
                  <span
                    className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold tabular-nums ${
                      i < 3 ? 'text-[#0d1016]' : 'bg-white/[0.04] text-slate-500'
                    }`}
                    style={i < 3 ? { background: MEDALS[i] } : undefined}
                  >
                    {i + 1}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center justify-between gap-2">
                      <span className="flex min-w-0 items-center gap-2">
                        <span className="truncate text-[13px] text-slate-200">{e.name}</span>
                        <span
                          className="shrink-0 rounded-md px-1.5 py-px text-[10px] font-semibold tracking-wide text-slate-100"
                          style={{
                            background: `${regionColor}40`,
                            boxShadow: `inset 0 0 0 1px ${regionColor}90`,
                          }}
                          title={`${REGION_NAMES[e.region]} region`}
                        >
                          {e.region}
                        </span>
                      </span>
                      <span className={`shrink-0 text-xs font-medium tabular-nums ${valueClass}`}>
                        {metric.fmt(v)}
                      </span>
                    </span>
                    <span className="relative mt-1.5 block h-1.5 w-full overflow-hidden rounded-full bg-white/[0.05]">
                      {isDiv && <span className="absolute inset-y-0 left-1/2 w-px bg-white/20" />}
                      <span
                        className="absolute inset-y-0 rounded-full"
                        style={
                          isDiv
                            ? {
                                background: scale.color(v),
                                width: `${pct / 2}%`,
                                left: v >= 0 ? '50%' : `${50 - pct / 2}%`,
                              }
                            : { background: scale.color(v), width: `${pct}%`, left: 0 }
                        }
                      />
                    </span>
                  </span>
                </button>
              </li>
            )
          })}
        </ol>
      ) : (
        <div className="p-4">
          <Empty>No state in this region has a value for this metric.</Empty>
        </div>
      )}
    </div>
  )
}
