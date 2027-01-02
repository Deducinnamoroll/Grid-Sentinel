import { useMemo } from 'react'
import DuckCurve from '../components/DuckCurve'
import PeakTimingPanel from '../components/PeakTimingPanel'
import { GrowthStage, GrowthDetail } from '../components/RenewableGrowth'
import { Empty, LazyMount } from '../components/ui'
import { zipColumns } from '../lib/data'
import { fmtMonth } from '../lib/format'

export default function RenewablesTab({ data }) {
  const monthly = useMemo(
    () => zipColumns(data.monthly).map((r) => ({ ...r, label: fmtMonth(r.month) })),
    [data.monthly],
  )
  return (
    <>
      <GrowthStage monthly={monthly} data={data} />
      <LazyMount heights={[1030, 1000, 690]}>
        {data.duck?.months?.length ? (
          <DuckCurve duck={data.duck} />
        ) : (
          <Empty>No SCADA profile data.</Empty>
        )}
      </LazyMount>
      <LazyMount heights={[1160, 1139, 735]}>
        <GrowthDetail monthly={monthly} data={data} />
      </LazyMount>
      <LazyMount heights={[1970, 1750, 1315]}>
        {data.peakTiming && <PeakTimingPanel timing={data.peakTiming} />}
      </LazyMount>
    </>
  )
}
