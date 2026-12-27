/** The state metrics, regions and colour scale. */
import { useMemo } from 'react'
import { fmtNum, fmtMW } from '../lib/format'
import { NO_DATA, SEQ_GRADIENT, diverging, DIV_GRADIENT, sequentialRamp } from '../lib/colors'

// study3 entity name (as cleaned by build_dashboard_data.py) -> map polygon
// ids in @svg-maps/india. DNH and DD is one merged UT in the data but two
// polygons on the map, so both light up together. Andaman & Nicobar and
// Lakshadweep are not on the national grid and have no rows.
export const MAP_IDS = {
  'Andhra Pradesh': ['ap'],
  'Arunachal Pradesh': ['ar'],
  Assam: ['as'],
  Bihar: ['br'],
  Chandigarh: ['ch'],
  Chhattisgarh: ['ct'],
  'DNH and DD': ['dn', 'dd'],
  Delhi: ['dl'],
  Goa: ['ga'],
  Gujarat: ['gj'],
  Haryana: ['hr'],
  'Himachal Pradesh': ['hp'],
  'J&K and Ladakh': ['jk'],
  Jharkhand: ['jh'],
  Karnataka: ['ka'],
  Kerala: ['kl'],
  'Madhya Pradesh': ['mp'],
  Maharashtra: ['mh'],
  Manipur: ['mn'],
  Meghalaya: ['ml'],
  Mizoram: ['mz'],
  Nagaland: ['nl'],
  Odisha: ['or'],
  Puducherry: ['py'],
  Punjab: ['pb'],
  Rajasthan: ['rj'],
  Sikkim: ['sk'],
  'Tamil Nadu': ['tn'],
  Telangana: ['tg'],
  Tripura: ['tr'],
  'Uttar Pradesh': ['up'],
  Uttarakhand: ['ut'],
  'West Bengal': ['wb'],
}

export const METRICS = [
  {
    id: 'energyMu',
    label: 'Energy, last 365 days',
    kind: 'log',
    ramp: 'sky',
    tone: 'sky',
    fmt: (v) => fmtNum(v) + ' MU',
  },
  {
    id: 'peakMw',
    label: 'Peak demand, last 365 days',
    kind: 'log',
    ramp: 'violet',
    tone: 'violet',
    fmt: (v) => fmtMW(v),
  },
  {
    id: 'growthPct',
    label: 'Energy growth vs prior year',
    kind: 'div',
    tone: 'rose',
    fmt: (v) => (v >= 0 ? '+' : '') + v.toFixed(1) + '%',
  },
  {
    id: 'shortageMu',
    label: 'Energy shortage, last 365 days',
    kind: 'log1p',
    ramp: 'amber',
    tone: 'amber',
    fmt: (v) => fmtNum(v, 1) + ' MU',
  },
]

export const REGIONS = ['NR', 'WR', 'SR', 'ER', 'NER']

// One scale shared by the map and the ranking, so a row's bar is the same
// colour as its state on the map (the ranking doubles as a legend).
export function useScale(entities, metric) {
  return useMemo(() => {
    const vals = entities.map((e) => e[metric.id]).filter((v) => v !== null && v !== undefined)
    if (!vals.length)
      return { color: () => NO_DATA, frac: () => 0, min: null, max: null, gradient: SEQ_GRADIENT }
    if (metric.kind === 'div') {
      const cap = Math.max(...vals.map(Math.abs), 1)
      return {
        color: (v) => diverging(v / cap),
        frac: (v) => Math.abs(v) / cap,
        min: -cap,
        max: cap,
        gradient: DIV_GRADIENT,
      }
    }
    const ramp = sequentialRamp(metric.ramp)
    const f = metric.kind === 'log1p' ? (v) => Math.log1p(v) : (v) => Math.log(Math.max(v, 1))
    const lo = f(Math.min(...vals))
    const hi = f(Math.max(...vals))
    const max = Math.max(...vals)
    return {
      color: (v) => ramp.color(hi === lo ? 1 : (f(v) - lo) / (hi - lo)),
      // Bar lengths are linear (true proportions); only the colour is log-scaled.
      frac: (v) => (max ? v / max : 0),
      min: Math.min(...vals),
      max,
      gradient: ramp.gradient,
    }
  }, [entities, metric])
}
