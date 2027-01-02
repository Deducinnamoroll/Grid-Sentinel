// Geometry and colour for the day chart (components/DayScene.jsx). Everything
// is drawn in a 100 by 100 box that stretches to the chart's real size.

export const SLOTS = 96
const LAST = SLOTS - 1

export const xOf = (i) => (i / LAST) * 100

export const maxOf = (values) => Math.max(...values.filter((v) => v !== null))
export const minOf = (values) => Math.min(...values.filter((v) => v !== null))

// Night, first light, low sun, midday.
const SKY = [
  [0, [22, 36, 48]],
  [0.12, [84, 62, 84]],
  [0.35, [186, 104, 82]],
  [0.68, [226, 168, 98]],
  [1, [240, 212, 150]],
]

function skyColor(light) {
  const hi = SKY.findIndex(([at]) => light <= at)
  if (hi <= 0) return `rgb(${SKY[0][1].join(' ')})`
  const [a, from] = SKY[hi - 1]
  const [b, to] = SKY[hi]
  const t = (light - a) / (b - a)
  return `rgb(${from.map((c, i) => Math.round(c + (to[i] - c) * t)).join(' ')})`
}

// The sky behind the chart is not decoration: its brightness at each hour is
// the country's solar output at that hour, against the day's highest.
export function skyGradient(solar) {
  const top = Math.max(1, maxOf(solar))
  const stops = []
  for (let i = 0; i <= LAST; i += 5) {
    const light = Math.max(0, Math.min(1, (solar[i] ?? 0) / top))
    stops.push(`${skyColor(light)} ${xOf(i).toFixed(1)}%`)
  }
  return `linear-gradient(90deg, ${stops.join(', ')})`
}

// Stacks the sources and returns one closed path per band.
export function stackBands(day, sources, yOf) {
  let base = new Array(SLOTS).fill(0)
  return sources.map((s) => {
    const top = base.map((v, i) => v + Math.max(0, day[s.key][i] ?? 0))
    const up = top.map((v, i) => `${xOf(i).toFixed(2)},${yOf(v).toFixed(2)}`)
    const down = base.map((v, i) => `${xOf(i).toFixed(2)},${yOf(v).toFixed(2)}`).reverse()
    const band = { ...s, base, top, path: `M${up.join('L')}L${down.join('L')}Z` }
    base = top
    return band
  })
}

// Missing readings leave a gap in the line rather than a drop to zero.
export function linePath(values, yOf) {
  let path = ''
  let pen = false
  values.forEach((v, i) => {
    if (v === null) {
      pen = false
      return
    }
    path += `${pen ? 'L' : 'M'}${xOf(i).toFixed(2)},${yOf(v).toFixed(2)}`
    pen = true
  })
  return path
}

// Where a band is thickest, so its name sits where there is room for it.
export function labelSpot(band) {
  let best = 4
  for (let i = 4; i < SLOTS - 6; i++) {
    if (band.top[i] - band.base[i] > band.top[best] - band.base[best]) best = i
  }
  return { slot: best, mid: (band.top[best] + band.base[best]) / 2 }
}
