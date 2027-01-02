import { useMemo } from 'react'
import ForecastPanel from '../components/ForecastPanel'
import ForecastAccuracy from '../components/ForecastAccuracy'
import RegionalForecastPanel from '../components/RegionalForecastPanel'
import RiskPanel from '../components/RiskPanel'
import RiskCalibration from '../components/RiskCalibration'
import AnomalyLog from '../components/AnomalyLog'
import ResearchFindings from '../components/ResearchFindings'
import { LazyMount } from '../components/ui'
import { expandRisk } from '../lib/data'

export default function ModelsTab({ data }) {
  const risk = useMemo(() => expandRisk(data.risk), [data.risk])
  const forecast = data.forecast || []
  return (
    <>
      <ForecastPanel forecast={forecast} />
      <LazyMount heights={[1313, 1100, 670]}>
        <ForecastAccuracy forecast={forecast} />
      </LazyMount>
      <LazyMount heights={[2550, 1480, 1030]}>
        <RegionalForecastPanel rows={data.regionalForecast || []} />
      </LazyMount>
      <LazyMount heights={[860, 787, 647]}>
        <RiskPanel risk={risk} />
      </LazyMount>
      <LazyMount heights={[1860, 1430, 780]}>
        <RiskCalibration calibration={data.calibration} />
      </LazyMount>
      <LazyMount heights={[653, 620, 609]}>
        <AnomalyLog
          forecast={forecast}
          risk={risk}
          thresholds={data.featureImportance?.thresholds}
        />
      </LazyMount>
      <LazyMount heights={[3680, 2010, 1990]}>
        <ResearchFindings
          hourDowHeatmap={data.hourDowHeatmap}
          monthSeasonality={data.monthSeasonality || []}
          solarHourRates={data.solarHourRates}
          resShareFindings={data.resShareFindings}
          featureImportance={data.featureImportance}
        />
      </LazyMount>
    </>
  )
}
