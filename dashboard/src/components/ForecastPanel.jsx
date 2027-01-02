import {
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts'
import { SectionCard, Stage, Facts, Empty, ChartTooltip } from './ui'
import { LEGEND } from '../lib/chart'
import { fmtMW, fmtNum, fmtDateLong, fmtDayMonth } from '../lib/format'

const METHOD =
  'The average of two models, LightGBM and a linear model in which recent demand counts ' +
  'differently for each weekday, retrained daily on all available history and given the ' +
  'weather forecast for the day it predicts, then scaled on holidays by how much demand ' +
  'dipped on the same holiday in past years (Diwali about -12%). Since 23 December 2026 it ' +
  "also gets each region's weather and corrects the days around Holi, Dussehra and Eid as " +
  "it does Diwali's, and takes out half of the bias it has shown on the same weekday over " +
  'the last half year (it ran high on Sundays and low on Tuesdays). In a 2024 to 2026 ' +
  'backtest that brought the average error from 2.35% without weather to 1.88%, the weekday ' +
  'correction to 1.80%, and averaging the two models (since 24 December) to 1.69%. On the ' +
  "719 days Grid-India published its own day-ahead error it was 1.64% against Grid-India's " +
  '2.40%. The shaded band is an 80% range: the forecast plus or minus the size of error the ' +
  'model has made on four days in five, from its errors at the same time of year once it ' +
  'has enough of them (otherwise its last 180), so the range widens in the hard summer ' +
  "months. NLDC publishes each day's report the following afternoon, so every forecast is " +
  'made for two days after the latest report: it appears the day before the day it ' +
  'predicts.'

export default function ForecastPanel({ forecast }) {
  if (!forecast.length) {
    return (
      <SectionCard title="Next-day peak demand forecast" accent="violet">
        <Empty>
          Forecast history is empty.{' '}
          <code className="rounded bg-white/10 px-1.5 py-0.5">ML/Study1/predict.py</code> runs daily
          via CI. Check back after the next run.
        </Empty>
      </SectionCard>
    )
  }

  const withActual = forecast.filter((r) => r.actual_mw !== null)
  const latest = forecast[forecast.length - 1]
  // The newest forecasts target days not reported yet, so show the most
  // recent forecast that has been scored next to the newest one.
  const lastScored = withActual.length ? withActual[withActual.length - 1] : null
  const mapes = withActual.map((r) => Math.abs(r.residual_mw) / r.actual_mw)
  const avgMape = mapes.length ? (mapes.reduce((a, b) => a + b, 0) / mapes.length) * 100 : null
  // 80% range: how often the actual has landed inside it. Close to 80% means
  // the range is honest; well above means it is too wide.
  const ranged = withActual.filter((r) => r.lower_mw != null && r.upper_mw != null)
  const inside = ranged.filter((r) => r.actual_mw >= r.lower_mw && r.actual_mw <= r.upper_mw).length
  const hasRange = latest.lower_mw != null && latest.upper_mw != null

  const chartData = forecast.map((r) => ({
    date: fmtDayMonth(r.target_date),
    '80% range': r.lower_mw != null && r.upper_mw != null ? [r.lower_mw, r.upper_mw] : null,
    Predicted: r.predicted_mw,
    Actual: r.actual_mw,
  }))
  const fmtCell = (v) => (Array.isArray(v) ? `${fmtMW(v[0])} to ${fmtMW(v[1])}` : fmtMW(v))

  return (
    <Stage
      mood="ahead"
      title={`${fmtMW(latest.predicted_mw)} expected on ${fmtDateLong(latest.target_date)}`}
      subtitle="The forecast for the day's highest demand, made for two days after the latest report and later checked against what came."
      method={METHOD}
    >
      <div className="grid gap-x-12 gap-y-8 lg:grid-cols-[17rem_minmax(0,1fr)]">
        <Facts
          className="max-lg:grid max-lg:grid-cols-2 max-lg:gap-x-8"
          items={[
            {
              label: hasRange ? 'Likely range, four days in five' : 'Made from data through',
              value: hasRange
                ? `${fmtNum(latest.lower_mw)} to ${fmtNum(latest.upper_mw)}`
                : latest.prediction_made_date,
              sub: hasRange ? 'MW' : null,
            },
            {
              label: 'Last day checked',
              value: lastScored ? fmtMW(lastScored.actual_mw) : 'N/A',
              sub: lastScored
                ? `${fmtDateLong(lastScored.target_date)}, forecast ${fmtMW(lastScored.predicted_mw)}`
                : null,
            },
            {
              label: 'Its error',
              value: lastScored
                ? `${lastScored.residual_mw >= 0 ? '+' : ''}${fmtNum(lastScored.residual_mw)} MW`
                : 'N/A',
              sub: lastScored
                ? `${((lastScored.residual_mw / lastScored.actual_mw) * 100).toFixed(1)}%, actual minus forecast`
                : null,
            },
            {
              label: 'Average error so far',
              value: avgMape !== null ? `${avgMape.toFixed(2)}%` : 'N/A',
              sub: ranged.length
                ? `inside the range on ${inside} of ${ranged.length} days (${Math.round((inside / ranged.length) * 100)}%)`
                : null,
            },
          ]}
        />
        <div className="h-80 min-w-0 lg:h-[29rem]">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
              <XAxis
                dataKey="date"
                minTickGap={36}
                stroke="rgba(255,255,255,0.3)"
                tick={{ fill: '#bcc1bb', fontSize: 13 }}
              />
              <YAxis
                stroke="rgba(255,255,255,0.3)"
                tick={{ fill: '#bcc1bb', fontSize: 13 }}
                tickFormatter={(v) => Math.round(v / 1000) + 'k'}
                width={44}
                domain={[
                  (min) => Math.floor((min - 10000) / 10000) * 10000,
                  (max) => Math.ceil((max + 10000) / 10000) * 10000,
                ]}
              />
              <Tooltip content={<ChartTooltip formatter={fmtCell} />} />
              <Legend {...LEGEND} />
              <Area
                type="monotone"
                dataKey="80% range"
                stroke="none"
                fill="#a99cf0"
                fillOpacity={0.3}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="Predicted"
                stroke="#c3b8ff"
                strokeWidth={2.25}
                dot={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="Actual"
                stroke="#f2b632"
                strokeWidth={2.25}
                dot={false}
                connectNulls={false}
                isAnimationActive={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>
    </Stage>
  )
}
