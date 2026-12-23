import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { ChartTooltip } from './ui'

// Plain names for the demand model's inputs (ML/Study1: lags, rolling
// statistics, calendar, and weather from ML/Study1/weather.py).
const WX = { tmax_c: 'max temp', tmean_c: 'mean temp', app_tmax_c: 'feels-like max', rh_mean_pct: 'humidity',
  precip_mm: 'rain', sw_rad_mj: 'sunshine', cdd: 'cooling degrees', hdd: 'heating degrees' }
const CAL = { dow: 'weekday', month: 'month', year: 'year', is_weekend: 'weekend', day_of_year: 'day of year' }
function demandLabel(f) {
  if (CAL[f]) return CAL[f]
  let m = f.match(/^max_demand_met_total_mw_(lag(\d+)|roll(\d+)_(mean|std)|today)$/)
  if (m) {
    if (m[2]) return m[2] === '1' ? 'peak a day before' : `peak ${m[2]} days before`
    if (m[3]) return `peak ${m[3]}-day ${m[4] === 'std' ? 'spread' : 'mean'}`
    return 'peak on made day'
  }
  m = f.match(/^wx_(?:(nr|wr|sr|er|ner)_)?(.+)_(t|chg)$/)
  if (m) {
    const v = WX[m[2]] || m[2].replace(/_/g, ' ')
    return `${m[1] ? m[1].toUpperCase() + ' ' : ''}${v}${m[3] === 'chg' ? ' change' : ''}`
  }
  return f
}

function ImportanceBar({ title, data, color }) {
  const max = Math.max(...data.map((d) => d.importance))
  return (
    <div className="rounded-2xl border border-white/8 bg-black/20 p-4">
      <div className="mb-3 text-xs font-medium uppercase tracking-wider text-slate-500">{title}</div>
      <div style={{ height: Math.max(180, data.length * 26) }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 4, right: 20, left: 8, bottom: 4 }}>
            <CartesianGrid stroke="rgba(255,255,255,0.06)" horizontal={false} />
            <XAxis type="number" stroke="rgba(255,255,255,0.3)" tick={{ fill: '#64748b', fontSize: 10 }} />
            <YAxis type="category" dataKey="feature" stroke="rgba(255,255,255,0.3)" tick={{ fill: '#94a3b8', fontSize: 10 }} width={130} />
            <Tooltip content={<ChartTooltip formatter={(v) => v + ' splits'} />} />
            <Bar dataKey="importance" radius={3} isAnimationActive={false}>
              {data.map((d, i) => (
                <Cell key={i} fill={color} fillOpacity={0.4 + 0.6 * (d.importance / max)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

export default function FeatureImportance({ featureImportance }) {
  if (!featureImportance) return null
  return (
    <div className="grid gap-4 sm:grid-cols-3">
      <ImportanceBar
        title="Demand forecast"
        data={featureImportance.study1Demand.map((d) => ({ ...d, feature: demandLabel(d.feature) }))}
        color="#a78bfa"
      />
      <ImportanceBar title="Violation classifier" data={featureImportance.study2Violation} color="#fb7185" />
      <ImportanceBar title="Ramp-shock classifier" data={featureImportance.study2Ramp} color="#38bdf8" />
    </div>
  )
}
