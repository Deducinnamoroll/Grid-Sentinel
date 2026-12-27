import { SectionCard, Pills, Empty, LazyMount } from '../components/ui'
import { useState, useMemo } from 'react'
import StatePanel from '../components/StatePanel'
import RegionsPanel from '../components/RegionsPanel'
import CompareStates from '../components/CompareStates'
import { fmtNum, fmtMW } from '../lib/format'
import { METRICS, useScale } from './stateMetrics'
import { IndiaMap, RegionFilter } from './StateMap'
import { RankList } from './StateRanking'
import { StateTrend } from './StateTrend'

function OtherEntities({ entities }) {
  const others = entities.filter((e) => !e.isState)
  if (!others.length) return null
  return (
    <SectionCard
      title="Other grid entities"
      subtitle="Rows in the state table that are not states or UTs (DVC, Railways, bulk consumers on the inter-state network, large industrial users), so they have no shape on the map."
      accent="emerald"
    >
      <div className="overflow-x-auto">
        <table className="w-full min-w-[420px] whitespace-nowrap text-xs">
          <thead className="text-left text-[11px] uppercase tracking-wider text-slate-500">
            <tr>
              <th className="py-1.5 font-medium">Entity</th>
              <th className="py-1.5 font-medium">Region</th>
              <th className="py-1.5 text-right font-medium">Energy, 365d</th>
              <th className="py-1.5 text-right font-medium">Peak, 365d</th>
              <th className="py-1.5 text-right font-medium">Latest day</th>
            </tr>
          </thead>
          <tbody>
            {others.map((e) => (
              <tr key={e.name} className="border-t border-white/5">
                <td className="py-1.5 text-slate-300">{e.name}</td>
                <td className="py-1.5 text-slate-400">{e.region}</td>
                <td className="py-1.5 text-right tabular-nums text-slate-300">
                  {fmtNum(e.energyMu)} MU
                </td>
                <td className="py-1.5 text-right tabular-nums text-slate-300">{fmtMW(e.peakMw)}</td>
                <td className="py-1.5 text-right tabular-nums text-slate-400">
                  {e.latestDemandMw === null ? 'not reported' : fmtMW(e.latestDemandMw)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </SectionCard>
  )
}

export default function StatesTab({ data }) {
  const [metricId, setMetricId] = useState('energyMu')
  const [selected, setSelected] = useState(data.entities.find((e) => e.isState)?.name || '')
  const metric = METRICS.find((m) => m.id === metricId)
  const [region, setRegion] = useState('all')
  const states = useMemo(() => data.entities.filter((e) => e.isState), [data.entities])
  // Scale over all states, not the filtered region, so a state's colour
  // never changes when the region filter does.
  const scale = useScale(states, metric)
  const regionCounts = useMemo(() => {
    const c = { all: states.length }
    states.forEach((e) => (c[e.region] = (c[e.region] || 0) + 1))
    return c
  }, [states])

  // Same shape the original single-page StatePanel was written against.
  const snapshot = useMemo(
    () => ({
      totals: { ...data.totals, date: data.asOf },
      states: data.entities
        .filter((e) => e.latestDemandMw !== null)
        .map((e) => ({
          state: e.name,
          region: e.region,
          max_demand_met_mw: e.latestDemandMw,
          shortage_max_demand_mw: e.latestShortageMw || 0,
        }))
        .sort((a, b) => b.max_demand_met_mw - a.max_demand_met_mw),
    }),
    [data],
  )

  const pick = (name) => {
    setSelected(name)
    document
      .getElementById('state-trend-select')
      ?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  return (
    <>
      <SectionCard
        title="India map"
        subtitle={`Per-state figures over the 365 days to ${data.asOf}. Growth compares with the 365 days before that, and is shown only where both years are complete. Click a state for its trend.`}
        accent="emerald"
      >
        <div className="mb-5 space-y-3">
          <Pills options={METRICS} value={metricId} onChange={setMetricId} />
          <RegionFilter value={region} onChange={setRegion} counts={regionCounts} />
        </div>
        {states.length ? (
          <div className="grid items-start gap-6 lg:grid-cols-[3fr_2fr]">
            <IndiaMap
              states={states}
              metric={metric}
              scale={scale}
              region={region}
              selected={selected}
              onSelect={pick}
            />
            <RankList
              states={region === 'all' ? states : states.filter((e) => e.region === region)}
              metric={metric}
              scale={scale}
              selected={selected}
              onSelect={pick}
            />
          </div>
        ) : (
          <Empty>No state data.</Empty>
        )}
        <p className="mt-4 text-[11px] leading-relaxed text-slate-600">
          J&amp;K and Ladakh report as one entity and are drawn as one shape. Map:{' '}
          <a
            href="https://github.com/VictorCazanave/svg-maps/tree/master/packages/india"
            target="_blank"
            rel="noopener noreferrer"
            className="underline decoration-white/20 hover:text-slate-400"
          >
            @svg-maps/india
          </a>{' '}
          by Victor Cazanave,{' '}
          <a
            href="https://creativecommons.org/licenses/by/4.0/"
            target="_blank"
            rel="noopener noreferrer"
            className="underline decoration-white/20 hover:text-slate-400"
          >
            CC BY 4.0
          </a>
          , recoloured. Boundaries are illustrative.
        </p>
      </SectionCard>
      <LazyMount minHeight={760}>
        {data.regions && <RegionsPanel regions={data.regions} />}
      </LazyMount>
      <StateTrend data={data} selected={selected} onSelect={setSelected} />
      <LazyMount minHeight={640}>
        <CompareStates data={data} />
      </LazyMount>
      <LazyMount minHeight={520}>
        <StatePanel study3Latest={snapshot} />
      </LazyMount>
      <LazyMount minHeight={300}>
        <OtherEntities entities={data.entities} />
      </LazyMount>
    </>
  )
}
