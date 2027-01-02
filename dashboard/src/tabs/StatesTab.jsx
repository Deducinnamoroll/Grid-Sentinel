import { SectionCard, Stage, Pills, Empty, LazyMount } from '../components/ui'
import { useState, useMemo } from 'react'
import DemandMosaic from '../components/DemandMosaic'
import RegionsPanel from '../components/RegionsPanel'
import CompareStates from '../components/CompareStates'
import { fmtNum, fmtMW, fmtDateLong } from '../lib/format'
import { METRICS, useScale } from './stateMetrics'
import { IndiaMap, RegionFilter } from './StateMap'
import { StateSkyline } from './StateRanking'
import { StateForecast, StateTrend } from './StateTrend'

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
        <table className="w-full min-w-[420px] whitespace-nowrap text-sm">
          <thead className="text-left text-sm text-slate-400">
            <tr>
              <th className="py-2 font-medium">Entity</th>
              <th className="py-2 font-medium">Region</th>
              <th className="py-2 text-right font-medium">Energy, 365d</th>
              <th className="py-2 text-right font-medium">Peak, 365d</th>
              <th className="py-2 text-right font-medium">Latest day</th>
            </tr>
          </thead>
          <tbody>
            {others.map((e) => (
              <tr key={e.name} className="border-t border-white/5">
                <td className="py-2 text-slate-300">{e.name}</td>
                <td className="py-2 text-slate-400">{e.region}</td>
                <td className="py-2 text-right tabular-nums text-slate-300">
                  {fmtNum(e.energyMu)} MU
                </td>
                <td className="py-2 text-right tabular-nums text-slate-300">{fmtMW(e.peakMw)}</td>
                <td className="py-2 text-right tabular-nums text-slate-400">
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

  // Beside the map on a wide screen, below it on a narrow one: 'nearest' only
  // scrolls when the state's own figures are out of sight.
  const pick = (name) => {
    setSelected(name)
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    document
      .getElementById('state-trend-select')
      ?.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'nearest' })
  }
  const shown = region === 'all' ? states : states.filter((e) => e.region === region)

  return (
    <>
      <Stage
        mood="land"
        title="Power use, state by state"
        subtitle={`The 365 days to ${fmtDateLong(data.asOf)}. Choose a state on the map to see its own record beside it.`}
      >
        {states.length ? (
          <>
            <div className="grid items-start gap-x-12 gap-y-10 md:grid-cols-2 xl:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
              <div className="min-w-0 xl:row-span-2">
                <div className="mb-5 flex flex-col items-start gap-3">
                  <Pills options={METRICS} value={metricId} onChange={setMetricId} />
                  <RegionFilter value={region} onChange={setRegion} counts={regionCounts} />
                </div>
                <IndiaMap
                  states={states}
                  metric={metric}
                  scale={scale}
                  region={region}
                  selected={selected}
                  onSelect={pick}
                />
              </div>
              <StateTrend data={data} selected={selected} onSelect={setSelected} />
              <StateForecast
                className="md:col-span-2 xl:col-span-1"
                fc={data.stateForecast?.[selected]}
                entity={data.entities.find((e) => e.name === selected)}
              />
            </div>
            <div className="mt-10">
              <StateSkyline
                states={shown}
                metric={metric}
                scale={scale}
                selected={selected}
                onSelect={pick}
              />
            </div>
          </>
        ) : (
          <Empty>No state data.</Empty>
        )}
        <p className="mt-4 max-w-5xl text-sm leading-relaxed text-slate-300">
          Growth compares with the 365 days before, and is shown only where both years are complete.
          J&amp;K and Ladakh report as one entity and are drawn as one shape. Map:{' '}
          <a
            href="https://github.com/VictorCazanave/svg-maps/tree/master/packages/india"
            target="_blank"
            rel="noopener noreferrer"
            className="underline decoration-white/30 hover:text-slate-50"
          >
            @svg-maps/india
          </a>{' '}
          by Victor Cazanave,{' '}
          <a
            href="https://creativecommons.org/licenses/by/4.0/"
            target="_blank"
            rel="noopener noreferrer"
            className="underline decoration-white/30 hover:text-slate-50"
          >
            CC BY 4.0
          </a>
          , recoloured. Boundaries are illustrative.
        </p>
      </Stage>
      <LazyMount heights={[1000, 821, 757]}>
        <DemandMosaic data={data} />
      </LazyMount>
      <LazyMount heights={[1040, 957, 608]}>
        {data.regions && <RegionsPanel regions={data.regions} />}
      </LazyMount>
      <LazyMount heights={[1290, 1125, 708]}>
        <CompareStates data={data} />
      </LazyMount>
      <LazyMount heights={[740, 697, 697]}>
        <OtherEntities entities={data.entities} />
      </LazyMount>
    </>
  )
}
