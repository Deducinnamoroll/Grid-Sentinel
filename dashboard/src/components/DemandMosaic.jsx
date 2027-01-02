/** The latest day's demand as one field of tiles: regions, then their states. */
import { useEffect, useMemo, useRef, useState } from 'react'
import { SectionCard, Empty } from './ui'
import { treemap } from '../lib/treemap'
import { fmtDateLong, fmtMW, fmtNum, REGION_NAMES } from '../lib/format'

// Deep enough for white text on every tile.
const TILE = { NR: '#256879', WR: '#8a5a1c', SR: '#64519a', ER: '#2c6e58', NER: '#97405a' }

function useSize() {
  const ref = useRef(null)
  const [size, setSize] = useState(null)
  useEffect(() => {
    const watch = new ResizeObserver(([e]) =>
      setSize({ w: e.contentRect.width, h: e.contentRect.height }),
    )
    watch.observe(ref.current)
    return () => watch.disconnect()
  }, [])
  return [ref, size]
}

function layout(entities, size) {
  if (!size?.w) return []
  const byRegion = Map.groupBy
    ? Map.groupBy(entities, (e) => e.region)
    : entities.reduce((m, e) => m.set(e.region, [...(m.get(e.region) || []), e]), new Map())
  const regions = [...byRegion].map(([region, list]) => ({
    region,
    list,
    value: list.reduce((a, e) => a + e.latestDemandMw, 0),
  }))
  return treemap(regions, 0, 0, size.w, size.h).flatMap((r) =>
    treemap(
      r.list.map((e) => ({ e, value: e.latestDemandMw })),
      r.x + 2,
      r.y + 2,
      r.w - 4,
      r.h - 4,
    ),
  )
}

function Tile({ tile }) {
  const { e, w, h } = tile
  const roomy = w > 74 && h > 44
  return (
    <div
      className={`absolute overflow-hidden rounded-[3px] border border-ground leading-tight text-white ${roomy ? 'p-2' : ''}`}
      style={{ left: tile.x, top: tile.y, width: w, height: h, background: TILE[e.region] }}
      title={`${e.name}, ${REGION_NAMES[e.region]}: ${fmtMW(e.latestDemandMw)}`}
    >
      {roomy && (
        <>
          <div className={w > 170 && h > 90 ? 'text-lg font-semibold' : 'text-sm font-medium'}>
            {e.name}
          </div>
          <div className="text-sm tabular-nums">{fmtNum(e.latestDemandMw)}</div>
        </>
      )}
    </div>
  )
}

export default function DemandMosaic({ data }) {
  const [ref, size] = useSize()
  const { totals } = data
  const reported = useMemo(
    () => data.entities.filter((e) => e.latestDemandMw !== null),
    [data.entities],
  )
  const tiles = useMemo(() => layout(reported, size), [reported, size])
  const short = reported.filter((e) => e.latestShortageMw > 0)

  return (
    <SectionCard
      title="Who used the power on the latest day"
      subtitle={`Each tile is sized by the highest demand met on ${fmtDateLong(data.asOf)}, in MW. The ${totals.stateCount} states, territories and other entities that reported add up to ${fmtMW(totals.totalDemand)}. Their peaks fall at different times, so this is more than the national peak.`}
    >
      {reported.length ? (
        <>
          <div className="mb-3 flex flex-wrap gap-x-6 gap-y-1 text-[15px] text-slate-200">
            {Object.entries(TILE).map(([region, color]) => (
              <span key={region} className="inline-flex items-center gap-2">
                <span className="h-3 w-3 rounded-sm" style={{ background: color }} />
                {REGION_NAMES[region]}
              </span>
            ))}
          </div>
          <div ref={ref} className="relative h-[34rem] w-full lg:h-[30rem]">
            {tiles.map((t) => (
              <Tile key={t.e.name} tile={t} />
            ))}
          </div>
          <p className="mt-3 text-[15px] leading-relaxed text-slate-200">
            {short.length
              ? `${short.length} reported a shortage at their peak, ${fmtMW(totals.totalShortage)} in all: ${short.map((e) => `${e.name} ${fmtMW(e.latestShortageMw)}`).join(', ')}.`
              : 'None of them reported a shortage at its peak.'}{' '}
            Hold the pointer over a small tile for its name.
          </p>
        </>
      ) : (
        <Empty>No state-level data available.</Empty>
      )}
    </SectionCard>
  )
}
