import { useLayoutEffect, useRef, useState } from 'react'

function TabIcon({ d }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className="hidden h-5 w-5 shrink-0 min-[900px]:block"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={d} />
    </svg>
  )
}

// One highlight that slides between tabs instead of each tab toggling its own.
function useHighlight(active) {
  const buttons = useRef({})
  const [box, setBox] = useState(null)
  useLayoutEffect(() => {
    const measure = () => {
      const el = buttons.current[active]
      if (!el) return
      setBox({
        width: el.offsetWidth,
        height: el.offsetHeight,
        transform: `translate(${el.offsetLeft}px, ${el.offsetTop}px)`,
      })
    }
    measure()
    // The bar's own size, not the window's: it also changes when fonts arrive.
    const observer = new ResizeObserver(measure)
    observer.observe(buttons.current[active].parentElement)
    return () => observer.disconnect()
  }, [active])
  return [buttons, box]
}

// The arrow keys, Home and End move between tabs, as the tab pattern expects.
function nextTab(tabs, active, key) {
  const i = tabs.findIndex((t) => t.id === active)
  const to = {
    ArrowRight: (i + 1) % tabs.length,
    ArrowLeft: (i - 1 + tabs.length) % tabs.length,
    Home: 0,
    End: tabs.length - 1,
  }[key]
  return to === undefined ? null : tabs[to]
}

export default function TabBar({ tabs, active, pending, onSelect, onPreload }) {
  const [buttons, highlight] = useHighlight(active)
  const onKeyDown = (e) => {
    const next = nextTab(tabs, active, e.key)
    if (!next) return
    e.preventDefault()
    buttons.current[next.id].focus()
    onSelect(next.id)
  }
  return (
    <nav
      aria-label="Dashboard sections"
      className="z-20 bg-ground px-5 py-3 sm:sticky sm:top-0 sm:px-8 lg:px-10"
    >
      <div
        role="tablist"
        onKeyDown={onKeyDown}
        className="relative grid grid-cols-3 gap-1 rounded-xl bg-[#28343a] p-1.5 sm:grid-cols-6"
      >
        {highlight && (
          <span
            className="tab-highlight absolute left-0 top-0 overflow-hidden rounded-lg bg-solar"
            style={highlight}
            aria-hidden="true"
          >
            {pending && (
              <span className="tab-progress absolute bottom-0 left-0 h-0.5 w-1/3 bg-[#2b2006]" />
            )}
          </span>
        )}
        {tabs.map((t) => {
          const on = active === t.id
          return (
            <button
              key={t.id}
              ref={(el) => {
                buttons.current[t.id] = el
              }}
              role="tab"
              id={`tab-${t.id}`}
              aria-controls={`panel-${t.id}`}
              tabIndex={on ? 0 : -1}
              type="button"
              aria-selected={on}
              aria-busy={on && pending}
              onClick={() => onSelect(t.id)}
              onMouseEnter={() => onPreload(t)}
              onFocus={() => onPreload(t)}
              className={`relative flex items-center justify-center gap-2.5 whitespace-nowrap rounded-lg px-1 py-2.5 text-sm font-semibold transition-colors duration-200 lg:justify-start lg:px-4 lg:text-[15px] ${
                on ? 'text-[#2b2006]' : 'text-slate-100 hover:bg-slate-50/10'
              }`}
            >
              <TabIcon d={t.icon} />
              <span className="text-left leading-tight">
                {t.label}
                <span
                  className={`hidden text-[13px] font-normal lg:block ${on ? '' : 'text-slate-400'}`}
                >
                  {t.hint}
                </span>
              </span>
            </button>
          )
        })}
      </div>
    </nav>
  )
}
