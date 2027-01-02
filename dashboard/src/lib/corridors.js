// Sign convention (checked against the parser and live values, e.g. WR->SR
// is a large WR export every day): ir_<a>_<b>_net = import minus export from
// region A's point of view, so a NEGATIVE net means power flowed A -> B.
// Charts plot -net, so "positive" always reads as "A to B".
import { REGION_NAMES } from './format'

export function ends(key) {
  const [a, b] = key.toUpperCase().split('_')
  return { a, b }
}

export function corridorName(a, b) {
  return `${REGION_NAMES[a]} to ${REGION_NAMES[b]}`
}

/** Which way a corridor's net flow ran, and how much. */
export function flowOf(item) {
  const { a, b } = ends(item.key)
  const [from, to] = item.net > 0 ? [b, a] : [a, b]
  return { from, to, mu: Math.abs(item.net) }
}
