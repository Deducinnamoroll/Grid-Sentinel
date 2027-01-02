import { LazyMount } from '../components/ui'
import { useMemo } from 'react'
import LiveStatus from '../components/LiveStatus'
import HistoricalExplorer from '../components/HistoricalExplorer'
import DayScene from '../components/DayScene'
import RecordsBoard from '../components/RecordsBoard'
import { zipColumns } from '../lib/data'

export default function OverviewTab({ data }) {
  const history = useMemo(() => zipColumns(data.history), [data.history])
  return (
    <>
      {data.dayIndex && <DayScene index={data.dayIndex} />}
      <LiveStatus dailySlim={data.latest || []} summary={data.summary} />
      <LazyMount heights={[1700, 1020, 1007]}>
        <RecordsBoard records={data.records} asOf={data.asOf} />
      </LazyMount>
      <LazyMount heights={[1000, 920, 875]}>
        <HistoricalExplorer
          history={history}
          era1Monthly={data.era1Monthly || []}
          era2CorridorCorr={data.era2CorridorCorr || []}
        />
      </LazyMount>
    </>
  )
}
