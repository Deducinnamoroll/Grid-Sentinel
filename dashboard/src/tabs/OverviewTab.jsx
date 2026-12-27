import { LazyMount } from '../components/ui'
import { useMemo } from 'react'
import LiveStatus from '../components/LiveStatus'
import HistoricalExplorer from '../components/HistoricalExplorer'
import DayView from '../components/DayView'
import RecordsBoard from '../components/RecordsBoard'
import { zipColumns } from '../lib/data'

export default function OverviewTab({ data }) {
  const history = useMemo(() => zipColumns(data.history), [data.history])
  return (
    <>
      <LiveStatus dailySlim={data.latest || []} summary={data.summary} />
      <LazyMount minHeight={1100}>
        <RecordsBoard records={data.records} asOf={data.asOf} />
      </LazyMount>
      <LazyMount minHeight={900}>{data.dayIndex && <DayView index={data.dayIndex} />}</LazyMount>
      <LazyMount minHeight={760}>
        <HistoricalExplorer
          history={history}
          era1Monthly={data.era1Monthly || []}
          era2CorridorCorr={data.era2CorridorCorr || []}
        />
      </LazyMount>
    </>
  )
}
