/** India's five grid regions and the power moving between them on one day. */
import { useMemo } from 'react'
import india from '@svg-maps/india'
import { fmtNum, REGION_NAMES } from '../lib/format'
import { corridorName, flowOf } from '../lib/corridors'

const AREA = { NR: '#35616b', WR: '#6b5334', SR: '#54507a', ER: '#3b6455', NER: '#74495a' }
const HUB = { NR: [215, 215], WR: [140, 370], SR: [212, 530], ER: [375, 345], NER: [552, 268] }
// Where each corridor's curve bows, in map units, to keep the seven apart.
const BEND = { er_sr: -30, er_wr: -26, er_nr: -24, ner_nr: 14, wr_nr: 26, wr_sr: 24, er_ner: 24 }
// Neighbours sit in the gaps the map leaves for them.
const NEIGHBOUR = {
  nepal: [338, 182],
  bhutan: [478, 196],
  bangladesh: [470, 372],
  myanmar: [556, 408],
}
const MAX_WIDTH = 24

// Which grid each state belongs to, as Grid-India groups them.
const REGION_STATES = {
  NR: 'jk,hp,pb,hr,ch,dl,ut,up,rj',
  WR: 'gj,mp,mh,ct,ga,dn,dd',
  SR: 'ap,tg,ka,kl,tn,py',
  ER: 'br,jh,or,wb,sk',
  NER: 'as,ar,mn,ml,mz,nl,tr',
}
const REGION_OF = Object.fromEntries(
  Object.entries(REGION_STATES).flatMap(([r, ids]) => ids.split(',').map((id) => [id, r])),
)

function ribbon(from, to, width, bend) {
  const [x1, y1] = HUB[from]
  const [x2, y2] = HUB[to]
  const len = Math.hypot(x2 - x1, y2 - y1)
  const ux = (x2 - x1) / len
  const uy = (y2 - y1) / len
  const cx = (x1 + x2) / 2 - uy * bend
  const cy = (y1 + y2) / 2 + ux * bend
  const angle = Math.atan2(y2 - cy, x2 - cx)
  // Stops short of the hub so the arrowhead lands on its rim.
  const ex = x2 - Math.cos(angle) * 36
  const ey = y2 - Math.sin(angle) * 36
  const half = width / 2 + 5
  const at = (along, across) =>
    [
      ex + Math.cos(angle) * along - Math.sin(angle) * across,
      ey + Math.sin(angle) * along + Math.cos(angle) * across,
    ].join(',')
  return {
    path: `M${x1},${y1}Q${cx},${cy} ${ex},${ey}`,
    head: `${at(12, 0)} ${at(-1, half)} ${at(-1, -half)}`,
    label: [(x1 + 2 * cx + ex) / 4, (y1 + 2 * cy + ey) / 4],
  }
}

function Neighbour({ item }) {
  const [x, y] = NEIGHBOUR[item.key]
  const name = item.key[0].toUpperCase() + item.key.slice(1)
  const text =
    item.net === 0 ? 'none' : `${fmtNum(Math.abs(item.net), 0)} ${item.net < 0 ? 'sold' : 'bought'}`
  return (
    <text x={x} y={y} textAnchor="middle" className="flow-text" fontSize="14" fill="#f3e6cf">
      <tspan x={x} fontWeight="600">
        {name}
      </tspan>
      <tspan x={x} dy="1.15em">
        {text}
      </tspan>
    </text>
  )
}

export default function FlowMap({ flows, neighbours, selected, onSelect }) {
  const curves = useMemo(() => {
    const all = flows.filter((i) => i.net !== null).map((i) => ({ key: i.key, ...flowOf(i) }))
    const max = Math.max(...all.map((f) => f.mu), 1)
    return all
      .map((f) => {
        // Bows are set for the direction the corridor is named in.
        const named = f.from === f.key.split('_')[0].toUpperCase()
        const width = Math.max(1.5, (f.mu / max) * MAX_WIDTH)
        return { ...f, width, ...ribbon(f.from, f.to, width, BEND[f.key] * (named ? 1 : -1)) }
      })
      .sort((a, b) => (a.key === selected) - (b.key === selected) || b.mu - a.mu)
  }, [flows, selected])

  return (
    <svg
      viewBox="20 0 600 700"
      className="mx-auto h-auto max-h-[52rem] w-full"
      role="group"
      aria-label="Map of India with the net energy moved between its five grid regions"
    >
      {india.locations.map((loc) => (
        <path
          key={loc.id}
          d={loc.path}
          fill={AREA[REGION_OF[loc.id]] || '#39444a'}
          stroke="#2a2a2f"
          strokeWidth="0.7"
        />
      ))}
      {curves.map((c) => {
        const on = c.key === selected
        const color = on ? '#ffd77a' : '#ef9d55'
        return (
          <g
            key={c.key}
            role="button"
            tabIndex={0}
            aria-pressed={on}
            aria-label={`${corridorName(c.from, c.to)}, ${fmtNum(c.mu, 1)} MU`}
            className="cursor-pointer"
            onClick={() => onSelect(c.key)}
            onKeyDown={(e) => {
              if (e.key !== 'Enter' && e.key !== ' ') return
              e.preventDefault()
              onSelect(c.key)
            }}
          >
            <path d={c.path} fill="none" stroke="transparent" strokeWidth={c.width + 16} />
            <path d={c.path} fill="none" stroke={color} strokeWidth={c.width} />
            <polygon points={c.head} fill={color} />
          </g>
        )
      })}
      {Object.entries(HUB).map(([k, [x, y]]) => (
        <g key={k} pointerEvents="none">
          <circle cx={x} cy={y} r="23" fill="#1b2024" stroke="#f3e6cf" strokeWidth="1.5" />
          <text x={x} y={y + 5} fontSize="14" fontWeight="600" textAnchor="middle" fill="#fff">
            {k === 'NER' ? 'N-East' : REGION_NAMES[k].replace('ern', '')}
          </text>
        </g>
      ))}
      {curves.map((c) => (
        <text
          key={c.key}
          x={c.label[0]}
          y={c.label[1] + 5}
          textAnchor="middle"
          fontSize="16"
          fontWeight="700"
          fill="#fff"
          className="flow-text"
        >
          {fmtNum(c.mu, 0)}
        </text>
      ))}
      {neighbours.map((n) => (
        <Neighbour key={n.key} item={n} />
      ))}
    </svg>
  )
}
