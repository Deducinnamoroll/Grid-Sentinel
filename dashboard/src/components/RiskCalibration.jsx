/** Whether a stated risk comes true as often as it says. */
import {
  Scatter,
  ScatterChart,
  XAxis,
  YAxis,
  ZAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts'
import { SectionCard, ChartBox, Empty } from './ui'
import { AXIS } from '../lib/chart'
import { fmtNum, pctTick } from '../lib/format'

function ReliabilityDiagram({ title, cal, color }) {
  if (!cal) return <Empty>Not enough labelled slots yet for {title.toLowerCase()}.</Empty>
  const pts = cal.bins.map((b) => ({
    predicted: b.predicted * 100,
    observed: b.observed * 100,
    n: b.n,
  }))
  const max = Math.ceil(Math.max(...pts.map((p) => Math.max(p.predicted, p.observed)), 1) / 5) * 5
  return (
    <ChartBox title={title}>
      <dl className="mb-4 flex flex-wrap gap-x-8 gap-y-2">
        {[
          ['ROC AUC', cal.auc.toFixed(3)],
          ['Average precision', cal.avgPrecision.toFixed(3)],
          ['Base rate', `${(cal.baseRate * 100).toFixed(1)}%`],
          ['Brier score', cal.brier.toFixed(4)],
        ].map(([k, v]) => (
          <div key={k}>
            <dt className="text-sm font-semibold text-slate-50">{k}</dt>
            <dd className="text-lg font-semibold tabular-nums text-slate-50">{v}</dd>
          </div>
        ))}
      </dl>
      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 8, right: 16, left: 0, bottom: 16 }}>
            <CartesianGrid stroke="rgba(255,255,255,0.06)" />
            <XAxis
              type="number"
              dataKey="predicted"
              name="Predicted"
              domain={[0, max]}
              {...AXIS}
              tickFormatter={pctTick}
              label={{
                value: 'Predicted risk',
                position: 'insideBottom',
                offset: -10,
                fill: '#bcc1bb',
                fontSize: 13,
              }}
            />
            <YAxis
              type="number"
              dataKey="observed"
              name="Observed"
              domain={[0, max]}
              {...AXIS}
              tickFormatter={pctTick}
              width={40}
            />
            <ZAxis range={[90, 90]} />
            <ReferenceLine
              segment={[
                { x: 0, y: 0 },
                { x: max, y: max },
              ]}
              stroke="rgba(255,255,255,0.3)"
              strokeDasharray="4 4"
            />
            <Tooltip
              cursor={{ strokeDasharray: '3 3', stroke: 'rgba(255,255,255,0.2)' }}
              content={({ active, payload }) =>
                active && payload?.length ? (
                  <div className="rounded-xl border border-white/10 bg-[#151c20]/95 px-3 py-2 text-sm shadow-xl">
                    <div className="text-slate-400">
                      Predicted{' '}
                      <span className="font-medium text-slate-200">
                        {payload[0].payload.predicted.toFixed(1)}%
                      </span>
                    </div>
                    <div className="text-slate-400">
                      Happened{' '}
                      <span className="font-medium text-slate-200">
                        {payload[0].payload.observed.toFixed(1)}%
                      </span>
                    </div>
                    <div className="text-slate-400">
                      {fmtNum(payload[0].payload.n)} slots in this decile
                    </div>
                  </div>
                ) : null
              }
            />
            <Scatter
              data={pts}
              fill={color}
              stroke="#202a2f"
              strokeWidth={2}
              line={{ stroke: color, strokeWidth: 2 }}
              isAnimationActive={false}
            />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-2 text-[15px] leading-relaxed text-slate-200">
        At its alert threshold ({(cal.threshold * 100).toFixed(1)}%) the model flagged{' '}
        {fmtNum(cal.flagged)} of {fmtNum(cal.n)} slots:{' '}
        <span className="font-semibold text-slate-50">
          {cal.precision === null ? 'N/A' : (cal.precision * 100).toFixed(0) + '%'}
        </span>{' '}
        of alerts were real, and it caught{' '}
        <span className="font-semibold text-slate-50">
          {cal.recall === null ? 'N/A' : (cal.recall * 100).toFixed(0) + '%'}
        </span>{' '}
        of the {fmtNum(cal.positives)} actual events.
      </p>
      {cal.baselineAvgPrecision != null && (
        <p className="mt-2 text-[15px] leading-relaxed text-slate-200">
          The bar to clear: ranking slots by {cal.baselineLabel}, with no model, gives an average
          precision of{' '}
          <span className="font-semibold text-slate-50">{cal.baselineAvgPrecision.toFixed(3)}</span>
          {cal.avgPrecision > cal.baselineAvgPrecision
            ? ', so the model adds to it.'
            : ', so on this log the model does not beat it.'}
        </p>
      )}
    </ChartBox>
  )
}

export default function RiskCalibration({ calibration }) {
  if (!calibration) return null
  const under = ['violation', 'ramp'].filter(
    (k) => calibration[k] && calibration[k].bins.slice(-3).every((b) => b.observed > b.predicted),
  )
  return (
    <SectionCard
      title="Is the risk score trustworthy?"
      subtitle="Predictions sorted into ten equal groups by stated risk, against how often the event then happened. On the dashed line the stated risk is honest; above it, events happen more often than the score says."
      accent="rose"
    >
      <div className="grid gap-x-12 gap-y-8 lg:grid-cols-2">
        <ReliabilityDiagram
          title="Frequency-violation risk"
          cal={calibration.violation}
          color="#fb7185"
        />
        <ReliabilityDiagram title="Ramp-shock risk" cal={calibration.ramp} color="#5bb9cb" />
      </div>
      {under.length > 0 && (
        <p className="mt-3 text-[15px] leading-relaxed text-slate-200">
          In the riskiest groups, {under.length === 2 ? 'both models' : `the ${under[0]} model`}{' '}
          understate the risk: events happen more often than the score says. Ranking is what the
          alerts rely on (ROC AUC above), so read the score as relative, not as a literal
          probability.
        </p>
      )}
    </SectionCard>
  )
}
