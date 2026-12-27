import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts'
import { ChartTooltip } from './ui'

// Plain names for the demand model's inputs (ML/Study1: lags, rolling
// statistics, calendar, and weather from ML/Study1/weather.py).
const WX = {
  tmax_c: 'max temp',
  tmean_c: 'mean temp',
  app_tmax_c: 'feels-like max',
  rh_mean_pct: 'humidity',
  precip_mm: 'rain',
  sw_rad_mj: 'sunshine',
  cdd: 'cooling degrees',
  hdd: 'heating degrees',
}
const CAL = {
  dow: 'weekday',
  month: 'month',
  year: 'year',
  is_weekend: 'weekend',
  day_of_year: 'day of year',
}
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

// Plain names for the risk models' inputs (ML/Study2/features.py).
const RISK = {
  freq_hz_lag1: 'frequency 15 min before',
  freq_hz_lag2: 'frequency 30 min before',
  freq_hz_lag3: 'frequency 45 min before',
  demand_met_mw_lag1: 'demand 15 min before',
  demand_met_mw_lag2: 'demand 30 min before',
  demand_met_mw_lag3: 'demand 45 min before',
  freq_hz_roll8_std: 'frequency swing, 2 h',
  demand_delta_roll8_std: 'demand-change swing, 2 h',
  demand_delta_mw: 'demand change',
  solar_delta_mw: 'solar change',
  solar_roll8_std: 'solar swing, 2 h',
  freq_hz_delta: 'frequency change',
  wind_delta_mw: 'wind change',
  hour: 'hour',
  dow: 'weekday',
  month: 'month',
  is_weekend: 'weekend',
  is_solar_hr: 'solar hours',
  net_trans_exchange_mw: 'cross-border exchange',
  study1_residual_mw: 'demand forecast miss',
  freq_now: 'frequency now',
  absdev: 'distance from 50 Hz',
  dist_band: 'distance to band edge',
  viol_lead_d1: 'same hour, a day before',
  viol_lead_d2: 'same hour, 2 days before',
  viol_lead_d7: 'same hour, a week before',
  same_slot_7d: 'same slot, last 7 days',
  freq_roll4_min: 'lowest frequency, last hour',
  freq_roll4_max: 'highest frequency, last hour',
  viol_now: 'violation now',
  viol_4: 'violations, last hour',
  viol_24h: 'violations, last day',
  minute: 'minute of the hour',
  slot: 'time of day',
  demand_now: 'demand now',
  ramp_now: 'ramp now',
  ramps_24h: 'ramps, last day',
  ramp_lead_d1: 'ramp same hour, a day before',
  ramp_lead_d2: 'ramp same hour, 2 days before',
  ramp_lead_d7: 'ramp same hour, a week before',
  ramp_same_slot_7d: 'ramps this slot, last 7 days',
  delta_yday_next1: 'yesterday, next 15 min change',
  delta_yday_next2: 'yesterday, change 30 min on',
  delta_yday_next3: 'yesterday, change 45 min on',
  delta_yday_next4: 'yesterday, change 60 min on',
  delta_yday_next_max: "yesterday's largest next-hour change",
  shape_gap: 'gap from usual frequency',
}
// The usual shape of the coming slots (add_shape_features): name + slots ahead.
const SHAPE = {
  carried: 'expected frequency',
  mean: 'usual frequency',
  hi: 'often high',
  lo: 'often low',
  hist7_: 'violations last 7 days',
  hist28_: 'violations last 28 days',
}
function riskLabel(f) {
  if (RISK[f]) return RISK[f]
  const m = f.match(/^(carried|mean|hi|lo|hist7_|hist28_)(\d)$/)
  return m ? `${SHAPE[m[1]]}, ${m[2] * 15} min on` : f
}
const named = (rows, label) => rows.map((d) => ({ ...d, feature: label(d.feature) }))

function ImportanceBar({ title, data, color }) {
  const max = Math.max(...data.map((d) => d.importance))
  return (
    <div className="rounded-2xl border border-white/8 bg-black/20 p-4">
      <div className="mb-3 text-xs font-medium uppercase tracking-wider text-slate-500">
        {title}
      </div>
      <div style={{ height: Math.max(180, data.length * 26) }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={data}
            layout="vertical"
            margin={{ top: 4, right: 20, left: 8, bottom: 4 }}
          >
            <CartesianGrid stroke="rgba(255,255,255,0.06)" horizontal={false} />
            <XAxis
              type="number"
              stroke="rgba(255,255,255,0.3)"
              tick={{ fill: '#64748b', fontSize: 10 }}
            />
            <YAxis
              type="category"
              dataKey="feature"
              stroke="rgba(255,255,255,0.3)"
              tick={{ fill: '#94a3b8', fontSize: 10 }}
              width={130}
            />
            <Tooltip content={<ChartTooltip formatter={(v) => v + '% of gain'} />} />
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
        title="Demand forecast (LightGBM half)"
        data={named(featureImportance.study1Demand, demandLabel)}
        color="#a78bfa"
      />
      <ImportanceBar
        title="Violation classifier"
        data={named(featureImportance.study2Violation, riskLabel)}
        color="#fb7185"
      />
      <ImportanceBar
        title="Ramp-shock classifier"
        data={named(featureImportance.study2Ramp, riskLabel)}
        color="#38bdf8"
      />
    </div>
  )
}
