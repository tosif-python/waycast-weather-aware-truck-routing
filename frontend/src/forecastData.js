// Each stop occupies the same visual width. Values and colors stay fixed across plans.
export const layers = {
  wind: { name: 'Wind', field: 'wind_mph', unit: 'mph', stops: [0, 10, 25, 35, 45, 55] },
  rain: { name: 'Rain', field: 'rain_in_h', unit: 'in/h', stops: [0, .02, .1, .25, .5, 1] },
  snow: { name: 'Snow', field: 'snow_in_h', unit: 'in/h', stops: [0, .1, .5, 1, 2, 3] },
}
export const palette = ['#bbf3ff', '#55c1ff', '#1d82ff', '#4844ed', '#9629e9', '#f082ff']
const rgb = palette.map(hex => hex.slice(1).match(/../g).map(pair => parseInt(pair, 16)))
const valid = n => Number.isFinite(n) && n >= 0

export function normalize(value, layer) {
  if (!valid(value)) return null
  const { stops } = layers[layer]
  const end = stops.length - 1
  for (let i = 1; i <= end; i++) {
    if (value <= stops[i]) {
      return (i - 1 + (value - stops[i - 1]) / (stops[i] - stops[i - 1])) / end
    }
  }
  return 1
}

export function indexForecast(slider) {
  const { hours, locations, anchor_utc: anchor } = slider ?? {}
  const start = Date.parse(anchor)
  if (!Array.isArray(hours) || hours.length !== 49 || !Array.isArray(locations) ||
      !Number.isFinite(start) || hours.some((h, i) => Date.parse(h) !== start + i * 3600000)) return null

  const byPosition = new Map()
  for (const location of locations) {
    if (!location) continue
    const { lat, lon, samples } = location
    if (!Number.isFinite(lat) || Math.abs(lat) > 90 || !Number.isFinite(lon) || Math.abs(lon) > 180) continue
    const key = lat + ',' + (lon === 180 ? -180 : lon)
    if (!byPosition.has(key)) byPosition.set(key, { lat, lon, rows: [] })
    byPosition.get(key).rows.push(samples)
  }
  // Merge duplicates once. A conflicting measurement at one location is unknown.
  const points = Array.from(byPosition.values(), ({ lat, lon, rows }) => {
    const series = {}
    for (const [layer, { field }] of Object.entries(layers)) {
      series[layer] = hours.map((hour, i) => {
        let value = null
        for (const row of rows) {
          const sample = row?.[i]
          if (sample?.forecast_time !== hour || !valid(sample[field])) continue
          if (value !== null && value !== sample[field]) return null
          value = sample[field]
        }
        return value
      })
    }
    return { lat, lon, series }
  })
  return { hours, points }
}

export function selectFrame(index, layer, hour) {
  if (!Number.isInteger(hour) || hour < 0 || hour > 48 || !Object.hasOwn(layers, layer))
    throw RangeError('Invalid forecast hour or layer')
  const values = index.points.map(p => p.series[layer][hour])
  const present = values.filter(valid)
  return {
    time: index.hours[hour], layer, values, available: present.length,
    min: present.length ? Math.min(...present) : null,
    max: present.length ? Math.max(...present) : null,
  }
}

// Pixel centers and support radii are in the same projected grid units.
// A nearer missing sample masks the cell, even when a more distant one has data.
export function raster(width, height, points, frame) {
  const size = width * height
  const weighted = new Float64Array(size)
  const weights = new Float64Array(size)
  const nearest = new Float64Array(size).fill(Infinity)
  const missing = new Uint8Array(size)
  for (let i = 0; i < points.length; i++) {
    const { x, y, radius } = points[i]
    const value = frame.values[i]
    const known = valid(value)
    const right = Math.min(width - 1, Math.floor(x + radius))
    const bottom = Math.min(height - 1, Math.floor(y + radius))
    for (let py = Math.max(0, Math.ceil(y - radius)); py <= bottom; py++) {
      const dy = (py - y) ** 2
      for (let px = Math.max(0, Math.ceil(x - radius)); px <= right; px++) {
        const d2 = ((px - x) ** 2 + dy) / (radius * radius)
        if (d2 >= 1) continue
        const k = py * width + px
        if (d2 < nearest[k] || (d2 === nearest[k] && !known)) {
          nearest[k] = d2
          missing[k] = known ? 0 : 1
        }
        if (known) {
          const weight = (1 - d2) ** 2 / Math.max(d2, 1e-12)
          weighted[k] += weight * value
          weights[k] += weight
        }
      }
    }
  }

  const pixels = new Uint8ClampedArray(size * 4)
  for (let i = 0; i < size; i++) {
    if (!weights[i] || missing[i]) continue
    const scale = normalize(weighted[i] / weights[i], frame.layer) * (rgb.length - 1)
    const lo = Math.min(Math.floor(scale), rgb.length - 2)
    for (let c = 0; c < 3; c++) {
      pixels[i * 4 + c] = rgb[lo][c] + (rgb[lo + 1][c] - rgb[lo][c]) * (scale - lo)
    }
    // Opacity indicates distance to the closest sample, never the number of samples.
    const fade = Math.min(1, (1 - nearest[i]) * 2)
    // Smoothstep softens the footprint edge without changing interpolated values.
    pixels[i * 4 + 3] = 148 * fade * fade * (3 - 2 * fade)
  }
  return pixels
}
