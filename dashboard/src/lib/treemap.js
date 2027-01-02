// Squarified treemap (Bruls, Huizing and van Wijk, 2000): fills a rectangle
// with one tile per item, areas in proportion, tiles as square as they can be.
function worst(row, side, scale) {
  const sum = row.reduce((a, d) => a + d.value, 0) * scale
  const max = row[0].value * scale
  const min = row[row.length - 1].value * scale
  return Math.max((side * side * max) / (sum * sum), (sum * sum) / (side * side * min))
}

export function treemap(items, x, y, w, h) {
  const rest = items.filter((d) => d.value > 0).sort((a, b) => b.value - a.value)
  const total = rest.reduce((a, d) => a + d.value, 0)
  if (!total || w <= 0 || h <= 0) return []
  const scale = (w * h) / total
  const out = []
  while (rest.length) {
    const side = Math.min(w, h)
    const row = [rest.shift()]
    while (rest.length && worst([...row, rest[0]], side, scale) <= worst(row, side, scale)) {
      row.push(rest.shift())
    }
    const thick = (row.reduce((a, d) => a + d.value, 0) * scale) / side
    let along = 0
    for (const d of row) {
      const len = (d.value * scale) / thick
      out.push(
        w >= h
          ? { ...d, x, y: y + along, w: thick, h: len }
          : { ...d, x: x + along, y, w: len, h: thick },
      )
      along += len
    }
    if (w >= h) {
      x += thick
      w -= thick
    } else {
      y += thick
      h -= thick
    }
  }
  return out
}
