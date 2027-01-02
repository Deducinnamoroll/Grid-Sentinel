import { useEffect, useState } from 'react'

// One file per month (public/data/days/YYYY-MM.json), fetched when first
// viewed and kept for the visit.
const cache = new Map()

function loadMonth(month) {
  if (!cache.has(month)) {
    const p = fetch(`/data/days/${month}.json`).then((r) => {
      if (!r.ok) throw new Error(`HTTP ${r.status}`)
      return r.json()
    })
    p.catch(() => cache.delete(month))
    cache.set(month, p)
  }
  return cache.get(month)
}

export function shiftDay(date, n) {
  const d = new Date(date + 'T00:00:00Z')
  d.setUTCDate(d.getUTCDate() + n)
  return d.toISOString().slice(0, 10)
}

// A day's 96 fifteen-minute readings. `day` is undefined while its month is
// loading, and null when the month has arrived without that day.
export function useDay(date) {
  const [month, setMonth] = useState(null)
  const [error, setError] = useState(null)
  const want = date.slice(0, 7)

  useEffect(() => {
    let alive = true
    setError(null)
    loadMonth(want)
      .then((m) => alive && setMonth({ id: want, ...m }))
      .catch((e) => alive && setError(e.message))
    return () => {
      alive = false
    }
  }, [want])

  const ready = month?.id === want
  return { day: ready ? (month.days[date] ?? null) : undefined, slots: month?.slots, error }
}
