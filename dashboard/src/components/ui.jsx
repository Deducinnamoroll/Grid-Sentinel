import { createContext, startTransition, useContext, useEffect, useRef, useState } from 'react'

function Heading({ title, subtitle, method, large }) {
  if (!title) return null
  const size = large
    ? 'text-[clamp(1.9rem,2.9vw,3.25rem)] leading-[1.06]'
    : 'text-2xl sm:text-[1.75rem]'
  return (
    <div className="mb-6">
      <h2 className={`font-display font-semibold text-slate-50 ${size}`}>{title}</h2>
      {subtitle && (
        <p className="mt-2 max-w-3xl text-base leading-relaxed text-slate-200">{subtitle}</p>
      )}
      {method && <Method>{method}</Method>}
    </div>
  )
}

// Long method notes stay on the page but out of the way until asked for.
export function Method({ label = 'How this is worked out', children }) {
  return (
    <details className="mt-3 max-w-4xl text-[15px] text-slate-300">
      <summary className="w-fit cursor-pointer text-slate-100 underline decoration-white/25 underline-offset-4 hover:decoration-white/70">
        {label}
      </summary>
      <p className="mt-2 leading-relaxed">{children}</p>
    </details>
  )
}

export function SectionCard({ title, subtitle, method, children }) {
  return (
    <section className="panel rounded-xl p-5 sm:p-8">
      <Heading title={title} subtitle={subtitle} method={method} />
      {children}
    </section>
  )
}

// A tab's opening card, in that tab's own light.
export function Stage({ title, subtitle, method, mood, children }) {
  return (
    <section className={`stage-${mood} rounded-xl p-5 sm:p-8`}>
      <Heading title={title} subtitle={subtitle} method={method} large />
      {children}
    </section>
  )
}

// Figures read down a margin beside their chart.
export function Facts({ items, className = '' }) {
  return (
    <dl
      className={`self-start divide-y divide-slate-600/70 border-y border-slate-600/70 ${className}`}
    >
      {items.map((it) => (
        <div key={it.label} className="py-3">
          <dt className="text-[15px] text-slate-300">{it.label}</dt>
          <dd className="font-display text-2xl font-semibold tabular-nums text-slate-50">
            {it.value}
          </dd>
          {it.sub && <dd className="text-sm leading-snug text-slate-300">{it.sub}</dd>}
        </div>
      ))}
    </dl>
  )
}

export function StatCard({ label, value, sub, tone = 'default' }) {
  const toneClass = {
    default: 'text-slate-50',
    warning: 'text-amber-300',
    critical: 'text-rose-300',
    good: 'text-emerald-300',
  }[tone]

  return (
    <div className="border-t border-slate-600 pt-3">
      <div className="text-sm text-slate-300">{label}</div>
      <div className={`mt-0.5 font-display text-2xl font-semibold tabular-nums ${toneClass}`}>
        {value}
      </div>
      {sub && <div className="mt-0.5 text-sm text-slate-400">{sub}</div>}
    </div>
  )
}

export function StatGrid({ children }) {
  return <div className="grid grid-cols-2 gap-x-8 gap-y-5 sm:grid-cols-4">{children}</div>
}

export function Badge({ tone = 'info', children }) {
  const text = {
    critical: 'text-rose-300',
    warning: 'text-amber-300',
    info: 'text-slate-400',
    good: 'text-emerald-300',
  }[tone]
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-semibold ${text}`}>
      {children}
    </span>
  )
}

export function Empty({ children }) {
  return (
    <div className="rounded-xl border border-white/6 bg-black/20 px-5 py-10 text-center text-sm text-slate-300">
      {children}
    </div>
  )
}

export function ChartTooltip({ active, payload, label, formatter }) {
  if (!active || !payload || !payload.length) return null
  return (
    <div className="rounded-xl border border-white/10 bg-[#151c20]/95 px-3 py-2 text-sm shadow-xl backdrop-blur-sm">
      <div className="mb-1 font-semibold text-slate-200">{label}</div>
      {payload.map((p, i) => (
        <div key={i} className="flex items-center gap-2 text-slate-400">
          <span className="h-2 w-2 rounded-full" style={{ background: p.color }} />
          <span>{p.name}:</span>
          <span className="font-medium text-slate-200">
            {formatter ? formatter(p.value, p.name) : p.value}
          </span>
        </div>
      ))}
    </div>
  )
}

// A chart inside a panel: a rule and a caption, not another box, with an
// optional right-side note.
export function ChartBox({ title, note, children, className = '' }) {
  return (
    <div className={`min-w-0 border-t border-slate-700 pt-4 ${className}`}>
      {(title || note) && (
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-[15px] font-medium text-slate-100">
          <span>{title}</span>
          {note && <span className="text-sm font-normal text-slate-300">{note}</span>}
        </div>
      )}
      {children}
    </div>
  )
}

// One joined control, so a set of choices reads as one thing to press.
export function Pills({ options, value, onChange }) {
  return (
    <div className="inline-flex max-w-full flex-wrap gap-1 rounded-lg bg-well p-1">
      {options.map((o) => (
        <button
          key={o.id}
          type="button"
          aria-pressed={value === o.id}
          onClick={() => onChange(o.id)}
          className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
            value === o.id
              ? 'bg-slate-100 text-ground'
              : 'text-slate-300 hover:bg-white/10 hover:text-slate-50'
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function Select({ id, label, value, onChange, options }) {
  return (
    <div className="flex min-w-0 items-center gap-2">
      {label && (
        <label htmlFor={id} className="text-sm font-medium text-slate-300">
          {label}
        </label>
      )}
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="min-w-0 max-w-full rounded-lg border border-white/10 bg-well px-3 py-2 text-[15px] text-slate-50"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value} className="bg-[#202a2f]">
            {o.label}
          </option>
        ))}
      </select>
    </div>
  )
}

// Whether the tab a component sits in is the visible one. App keeps visited
// tabs mounted (hidden) so switching back is instant; anything that would
// start work on its own, like LazyMount below, checks this first.
// oxlint-disable-next-line react/only-export-components -- only affects live reload while developing
export const TabActiveContext = createContext(true)

// Renders its children only once they come near the screen, then keeps them.
// A tab's lower sections (several charts with thousands of points each) are
// what made switching tabs freeze; with this only what is in view is built on
// the switch, and the rest as the reader scrolls. The placeholder keeps
// roughly the section's height so the page does not jump.
// Sections are built one at a time, nearest the screen first. Each Recharts
// chart ends its first render with a synchronous pass React cannot pause, so
// when a fast scroll or a tab switch brought several sections in at once they
// were all built in one block and the page froze for up to 1.5 s (measured
// 2026-11-20). Now the next section starts only after the previous one is on
// screen, and the browser gets a frame in between to scroll and paint.
const mountQueue = new Set()
let mounting = false

function pumpMounts() {
  if (mounting || mountQueue.size === 0) return
  let next = null
  let best = Infinity
  for (const job of mountQueue) {
    const r = job.el.getBoundingClientRect()
    const dist = r.bottom < 0 ? -r.bottom : Math.max(0, r.top - window.innerHeight)
    if (dist < best) {
      best = dist
      next = job
    }
  }
  mountQueue.delete(next)
  mounting = true
  // Released by the section once it has rendered; the timer is a fallback.
  next.timer = setTimeout(() => releaseMount(next), 1500)
  next.start()
}

function releaseMount(job) {
  if (job.released) return
  job.released = true
  clearTimeout(job.timer)
  requestAnimationFrame(() =>
    setTimeout(() => {
      mounting = false
      pumpMounts()
    }, 0),
  )
}

// Recharts' ResponsiveContainer draws its chart a frame or two after mounting,
// once it has measured its box, and that draw is the expensive part. So a
// section counts as built only when each of its charts has an SVG.
function releaseWhenDrawn(job, box, frames = 0) {
  if (job.released) return
  const pending =
    box &&
    [...box.querySelectorAll('.recharts-responsive-container')].some((c) => !c.querySelector('svg'))
  if (pending && frames < 30) requestAnimationFrame(() => releaseWhenDrawn(job, box, frames + 1))
  else releaseMount(job)
}

// `heights` are the section's measured heights on a phone, a tablet and a
// desktop. A single number left the phone page growing by half as it was read.
export function LazyMount({ children, heights }) {
  const [phone, tablet, desktop] = heights
  const active = useContext(TabActiveContext)
  const ref = useRef(null)
  const job = useRef(null)
  const box = useRef(null)
  const [show, setShow] = useState(false)
  useEffect(() => {
    if (show || !active) return
    const el = ref.current
    if (!el || typeof IntersectionObserver === 'undefined') {
      setShow(true)
      return
    }
    const entry = {
      el,
      // A transition: React builds the section in small slices it can pause.
      start: () => startTransition(() => setShow(true)),
    }
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          io.disconnect()
          job.current = entry
          mountQueue.add(entry)
          pumpMounts()
        }
      },
      { rootMargin: '600px 0px' },
    )
    io.observe(el)
    return () => {
      io.disconnect()
      // Left the tab before its turn came: drop it, it re-queues on return.
      if (mountQueue.delete(entry)) job.current = null
    }
  }, [show, active])
  // Runs after the section and its charts have committed.
  useEffect(() => {
    if (show && job.current) releaseWhenDrawn(job.current, box.current)
  }, [show])
  useEffect(() => () => job.current && releaseMount(job.current), [])
  if (show)
    return (
      <div ref={box} className="lazy-in">
        {children}
      </div>
    )
  return (
    <div
      ref={ref}
      style={{ '--phone': `${phone}px`, '--tablet': `${tablet}px`, '--desktop': `${desktop}px` }}
      className="lazy-slot panel rounded-xl"
      aria-hidden="true"
    />
  )
}
