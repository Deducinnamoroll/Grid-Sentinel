import { memo, useDeferredValue, useEffect, useLayoutEffect, useRef, useState } from 'react'
import Masthead from './components/Masthead'
import TabBar from './components/TabBar'
import Footer from './components/Footer'
import { TabActiveContext } from './components/ui'
import { loadData, peekData } from './lib/data'

// Each tab is its own JS chunk and its own JSON file (public/data/<id>.json),
// so opening the site only downloads what the first tab needs. The rest are
// fetched in the background once it is on screen.
const TABS = [
  {
    id: 'overview',
    label: 'Overview',
    hint: "Today's grid",
    icon: 'M3 12h4l3-8 4 16 3-8h4',
    load: () => import('./tabs/OverviewTab'),
  },
  {
    id: 'states',
    label: 'States',
    hint: 'Map and trends',
    icon: 'M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14',
    load: () => import('./tabs/StatesTab'),
  },
  {
    id: 'flows',
    label: 'Power flows',
    hint: 'Regions, borders',
    icon: 'M4 8h13l-3-3M20 16H7l3 3',
    load: () => import('./tabs/FlowsTab'),
  },
  {
    id: 'renewables',
    label: 'Renewables',
    hint: 'Solar, wind, duck',
    icon: 'M12 3v2M12 19v2M5 12H3M21 12h-2M6.3 6.3 4.9 4.9M19.1 19.1l-1.4-1.4M6.3 17.7l-1.4 1.4M19.1 4.9l-1.4 1.4M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0z',
    load: () => import('./tabs/RenewablesTab'),
  },
  {
    id: 'reliability',
    label: 'Reliability',
    hint: 'Frequency, outages',
    icon: 'M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6l-8-3zM9 12l2 2 4-4',
    load: () => import('./tabs/ReliabilityTab'),
  },
  {
    id: 'models',
    label: 'Models',
    hint: 'Forecasts, risk',
    icon: 'M4 19V5M4 19h16M8 15l3-4 3 2 5-6',
    load: () => import('./tabs/ModelsTab'),
  },
]

// Tab code, cached the same way as tab data: a promise while loading, then the
// component itself so a revisit renders in the same frame.
const modPending = new Map()
const modReady = new Map()

function loadModule(tab) {
  if (!modPending.has(tab.id)) {
    const p = tab.load().then((m) => m.default)
    p.then(
      (C) => modReady.set(tab.id, C),
      () => modPending.delete(tab.id),
    )
    modPending.set(tab.id, p)
  }
  return modPending.get(tab.id)
}

function loadTab(tab) {
  return Promise.all([loadModule(tab), loadData(tab.id)])
}

function instantView(id) {
  const Component = modReady.get(id)
  const data = peekData(id)
  return Component && data ? { id, Component, data } : null
}

function tabFromHash() {
  const id = window.location.hash.replace('#', '')
  return TABS.some((t) => t.id === id) ? id : 'overview'
}

// Keeps the last fully loaded tab on screen until the next one has both its
// code and its data, so switching never collapses the page into a spinner.
function useTabView(active) {
  const [view, setView] = useState(() => instantView(active))
  const [error, setError] = useState(null)

  useEffect(() => {
    let alive = true
    setError(null)
    loadTab(TABS.find((t) => t.id === active))
      .then(([Component, data]) => alive && setView({ id: active, Component, data }))
      .catch((err) => alive && setError(err.message))
    return () => {
      alive = false
    }
  }, [active])

  // Already cached: show it now rather than one effect later.
  const shown = view?.id === active ? view : instantView(active) || view
  return { shown, pending: !error && shown?.id !== active, error }
}

// Shown only on the very first load, shaped like the chart it stands in for.
function Skeleton() {
  return (
    <div aria-busy="true" aria-label="Loading">
      <div className="space-y-6 px-5 pt-6 sm:px-8 lg:px-10">
        <div className="skeleton h-[34rem] rounded-xl" />
        <div className="skeleton h-72 rounded-xl" />
      </div>
    </div>
  )
}

// A visited tab that is not on screen: kept mounted at full width (so its
// charts need no redraw on return) but with no height and not painted. Its
// content is skipped too: turning a phone or resizing the window used to redraw
// the charts of every visited tab at once and froze the page for about a second.
const HIDDEN = {
  height: 0,
  overflow: 'hidden',
  visibility: 'hidden',
  contentVisibility: 'hidden',
  contain: 'layout paint',
}

// The tab being left, during the crossfade: laid over the new one and moved up
// by the distance the page was scrolled, so it stays still on screen while it
// fades. The clip stops that moved part from showing above the tab area.
const leavingStyle = (shift) => ({
  position: 'absolute',
  insetInline: 0,
  top: -shift,
  zIndex: 10,
  pointerEvents: 'none',
  clipPath: `inset(${shift}px -100px 0 -100px)`,
})

// Switching tabs: the old tab fades out where it was while the new one fades
// in already at its top. Scrolling smoothly to the top instead showed the
// middle of the new tab first and then travelled 1,000 to 2,000 px, which read
// as the content jumping (measured 2026-12-15).
function useCrossfade(id, navAnchor) {
  const [leaving, setLeaving] = useState(null)
  const prev = useRef(id)
  // Tracked here because by the time the effect below runs, a shorter new tab
  // may already have made the browser clamp the scroll position.
  const scrollY = useRef(0)
  useEffect(() => {
    const onScroll = () => (scrollY.current = window.scrollY)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  // Before paint, so the swap, the scroll and the overlay land in one frame.
  useLayoutEffect(() => {
    const from = prev.current
    prev.current = id
    if (!from || !id || from === id) return
    const before = scrollY.current
    // Where the tab bar reaches its sticky position at the top of the window.
    const top = navAnchor.current.getBoundingClientRect().top + window.scrollY
    const after = Math.min(before, Math.round(top))
    if (window.scrollY !== after) window.scrollTo({ top: after, behavior: 'instant' })
    scrollY.current = after
    setLeaving({ id: from, shift: before - after })
    // Normally removed when its fade ends (onAnimationEnd). A timer matching
    // the fade cut it short whenever building the new tab delayed the first
    // frame, so this is only for when no animation runs (reduced motion).
    const t = setTimeout(() => setLeaving(null), 1500)
    return () => clearTimeout(t)
  }, [id, navAnchor])

  return [leaving, () => setLeaving(null)]
}

// A tab's content, skipped on re-render unless its component or data change.
// Without this every switch re-rendered every kept tab's charts, which made
// switching slower the more tabs had been visited (measured 2026-11-10).
const TabContent = memo(function TabContent({ Component, data }) {
  return <Component data={data} />
})

function App() {
  // `active` drives the tab bar and updates at once; the content follows
  // `contentId`, a deferred copy, so React builds a new tab in the background
  // in small slices while the old one stays on screen and the highlight moves.
  const [active, setActive] = useState(tabFromHash)
  const contentId = useDeferredValue(active)
  const { shown, pending: loading, error } = useTabView(contentId)
  const pending = loading || contentId !== active

  // Every tab visited stays mounted, so switching back costs nothing. Before
  // this (measured 2026-11-10) each switch rebuilt every chart of the tab and
  // blocked the page for 0.7 to 1.5 s.
  const [visited, setVisited] = useState([])
  useEffect(() => {
    if (shown) setVisited((v) => (v.some((x) => x.id === shown.id) ? v : [...v, shown]))
  }, [shown])
  const views = shown && !visited.some((v) => v.id === shown.id) ? [...visited, shown] : visited
  const [asOf, setAsOf] = useState(null)
  const navAnchor = useRef(null)
  const [leaving, endLeaving] = useCrossfade(shown?.id, navAnchor)

  useEffect(() => {
    const onHash = () => setActive(tabFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  useEffect(() => {
    const d = shown?.data?.asOf
    if (d) setAsOf((prev) => (prev && prev > d ? prev : d))
  }, [shown])

  // Once the first tab is on screen, fetch the others while the browser is
  // idle, so later switches are instant. About 750 KB in total, before gzip.
  const firstShown = Boolean(shown)
  useEffect(() => {
    if (!firstShown) return
    const idle = window.requestIdleCallback || ((fn) => setTimeout(fn, 1200))
    const cancel = window.cancelIdleCallback || clearTimeout
    const handle = idle(() => TABS.forEach((t) => loadTab(t).catch(() => {})))
    return () => cancel(handle)
  }, [firstShown])

  const select = (id) => {
    if (id === active) return
    // pushState rather than location.hash: no jump-to-anchor scroll.
    window.history.pushState(null, '', `#${id}`)
    setActive(id)
  }

  return (
    <main className="page min-h-screen text-slate-200">
      <Masthead asOfDate={asOf} />
      <div ref={navAnchor} className="h-0" aria-hidden="true" />
      <TabBar
        tabs={TABS}
        active={active}
        pending={pending}
        onSelect={select}
        onPreload={(t) => loadTab(t).catch(() => {})}
      />

      <div className="flex flex-col">
        {error && (
          <div className="m-5 rounded-xl bg-amber-400/10 px-5 py-3 text-center text-sm text-amber-300">
            Couldn't load this tab ({error}). Run{' '}
            <code className="rounded bg-white/10 px-1.5 py-0.5">
              python Pipeline/build_dashboard_data.py
            </code>{' '}
            to generate its data.
          </div>
        )}
        {!shown && !error && <Skeleton />}
        {views.length > 0 && (
          <div className="relative">
            {views.map((v) => {
              const on = v.id === shown?.id
              const out = !on && leaving?.id === v.id
              return (
                <TabActiveContext.Provider key={v.id} value={on}>
                  <div
                    role="tabpanel"
                    id={`panel-${v.id}`}
                    aria-labelledby={`tab-${v.id}`}
                    aria-hidden={!on}
                    inert={!on}
                    onAnimationEnd={
                      out ? (e) => e.target === e.currentTarget && endLeaving() : undefined
                    }
                    style={on ? undefined : out ? leavingStyle(leaving.shift) : HIDDEN}
                    className={`tab-view flex flex-col gap-6 ${on ? 'tab-in' : out ? 'tab-out' : ''}`}
                  >
                    <TabContent Component={v.Component} data={v.data} />
                  </div>
                </TabActiveContext.Provider>
              )
            })}
          </div>
        )}

        <Footer />
      </div>
    </main>
  )
}

export default App
