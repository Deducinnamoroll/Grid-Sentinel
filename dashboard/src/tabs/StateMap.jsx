/** The map of India and its region filter. */
import { useState, useMemo } from 'react'
import india from '@svg-maps/india'
import { REGION_NAMES } from '../lib/format'
import { REGION_COLORS, NO_DATA } from '../lib/colors'
import { MAP_IDS, REGIONS } from './stateMetrics'

export function RegionFilter({ value, onChange, counts }) {
  const opts = [
    { id: 'all', label: 'All regions' },
    ...REGIONS.map((r) => ({ id: r, label: REGION_NAMES[r] })),
  ]
  return (
    <div className="flex flex-wrap gap-2">
      {opts.map((o) => {
        const active = value === o.id
        const color = o.id === 'all' ? '#94a3b8' : REGION_COLORS[o.id]
        return (
          <button
            key={o.id}
            type="button"
            onClick={() => onChange(o.id)}
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition ${
              active
                ? 'text-slate-100'
                : 'border-white/8 bg-white/[0.02] text-slate-400 hover:border-white/20 hover:text-slate-200'
            }`}
            style={active ? { borderColor: color, background: `${color}2e` } : undefined}
          >
            <span className="h-2 w-2 rounded-full" style={{ background: color }} />
            {o.label}
            <span className="tabular-nums text-slate-500">{counts[o.id] || 0}</span>
          </button>
        )
      })}
    </div>
  )
}

export function IndiaMap({ states, metric, scale, region, selected, onSelect }) {
  const [hover, setHover] = useState(null)
  const byId = useMemo(() => {
    const m = {}
    states.forEach((e) => (MAP_IDS[e.name] || []).forEach((id) => (m[id] = e)))
    return m
  }, [states])
  const hovered = hover ? byId[hover.id] : null

  return (
    <div className="relative" onMouseLeave={() => setHover(null)}>
      <svg
        viewBox={india.viewBox}
        className="mx-auto h-auto w-full max-w-[520px]"
        role="img"
        aria-label={`India map: ${metric.label}`}
      >
        {india.locations.map((loc) => {
          const e = byId[loc.id]
          const v = e ? e[metric.id] : null
          const isSel = e && selected === e.name
          const dimmed = region !== 'all' && (!e || e.region !== region)
          return (
            <path
              key={loc.id}
              d={loc.path}
              fill={v === null || v === undefined ? NO_DATA : scale.color(v)}
              fillOpacity={dimmed ? 0.15 : 1}
              stroke={isSel ? '#f8fafc' : '#0d1016'}
              strokeWidth={isSel ? 1.6 : 0.6}
              className={e ? 'cursor-pointer hover:opacity-80' : ''}
              onMouseMove={(ev) => {
                const box = ev.currentTarget.ownerSVGElement.parentNode.getBoundingClientRect()
                setHover({
                  id: loc.id,
                  name: loc.name,
                  x: ev.clientX - box.left,
                  y: ev.clientY - box.top,
                })
              }}
              onClick={() => e && onSelect(e.name)}
            >
              <title>
                {e
                  ? `${e.name}: ${v === null ? 'N/A' : metric.fmt(v)}`
                  : `${loc.name}: not on the national grid`}
              </title>
            </path>
          )
        })}
      </svg>
      {hover && (
        <div
          className="pointer-events-none absolute z-10 rounded-xl border border-white/10 bg-[#0a0c11]/95 px-3 py-2 text-xs shadow-xl"
          style={{ left: Math.min(hover.x + 14, 380), top: hover.y + 14 }}
        >
          <div className="font-semibold text-slate-200">{hovered ? hovered.name : hover.name}</div>
          {hovered ? (
            <>
              <div className="text-slate-400">
                {metric.label}:{' '}
                <span className="font-medium text-slate-200">
                  {hovered[metric.id] === null ? 'N/A' : metric.fmt(hovered[metric.id])}
                </span>
              </div>
              <div className="flex items-center gap-1.5 text-slate-500">
                <span
                  className="h-1.5 w-1.5 rounded-full"
                  style={{ background: REGION_COLORS[hovered.region] }}
                />
                {REGION_NAMES[hovered.region]} region · click for trend
              </div>
            </>
          ) : (
            <div className="text-slate-500">No grid data (island UT, not on the national grid)</div>
          )}
        </div>
      )}
      <div className="mx-auto mt-3 max-w-[360px]">
        <div className="h-2 rounded-full" style={{ background: scale.gradient }} />
        <div className="mt-1 flex justify-between text-[11px] tabular-nums text-slate-500">
          <span>{scale.min === null ? '' : metric.fmt(scale.min)}</span>
          {metric.kind === 'div' && <span>0%</span>}
          <span>{scale.max === null ? '' : metric.fmt(scale.max)}</span>
        </div>
        {metric.kind !== 'div' && (
          <div className="mt-0.5 text-center text-[10px] text-slate-600">
            map colour on a log scale
          </div>
        )}
      </div>
    </div>
  )
}
