// Synthetic forecast fixtures for offline tests only.
import test from 'node:test'
import assert from 'node:assert/strict'
import { indexForecast, layers, normalize, raster, selectFrame } from '../src/forecastData.js'

const hours = Array.from({ length: 49 }, (_, i) => new Date(Date.UTC(2030, 0, 1, i)).toISOString())
const location = (lat, lon) => ({ lat, lon, samples: hours.map((forecast_time, i) =>
  ({ forecast_time, wind_mph: i, rain_in_h: i / 100, snow_in_h: i / 10 })) })
const slider = (...locations) => ({ anchor_utc: hours[0], hours, locations })

test('a null location cannot hide other genuine forecast rows', () => {
  const index = indexForecast(slider(null, location(1, 2)))
  assert.deepEqual(selectFrame(index, 'wind', 48).values, [48])
})

test('anchor and hour 48 read original forecast timestamps', () => {
  const index = indexForecast(slider(location(1, 2)))
  for (const hour of [0, 1, 24, 48]) {
    const frame = selectFrame(index, 'wind', hour)
    assert.equal(frame.time, hours[hour])
    assert.deepEqual(frame.values, [hour])
  }
  for (const bad of [-1, 49, 1.5]) assert.throws(() => selectFrame(index, 'wind', bad))
})

test('missing or irregular timeline is unavailable', () => {
  assert.equal(indexForecast(null), null)
  assert.equal(indexForecast({ ...slider(), hours: hours.slice(1) }), null)
  assert.equal(indexForecast({ ...slider(), anchor_utc: hours[1] }), null)
  assert.equal(indexForecast({ ...slider(), hours: hours.toReversed() }), null)
})

test('layer switching preserves provider units and selected hour', () => {
  const index = indexForecast(slider(location(1, 2)))
  for (const [key, unit, expected] of [['wind', 'mph', 20], ['rain', 'in/h', .2], ['snow', 'in/h', 2]]) {
    assert.equal(layers[key].unit, unit)
    assert.deepEqual(selectFrame(index, key, 20).values, [expected])
  }
  assert.throws(() => selectFrame(index, 'invalid', 0))
})

test('missing, invalid and stale readings are never zero-filled', () => {
  const p = location(1, 2)
  p.samples[1] = null
  p.samples[2].wind_mph = null
  p.samples[3].forecast_time = hours[4]
  p.samples[4].wind_mph = NaN
  p.samples[5].wind_mph = -1
  const index = indexForecast(slider(p))
  for (const hour of [1, 2, 3, 4, 5]) {
    const frame = selectFrame(index, 'wind', hour)
    assert.equal(frame.available, 0)
    assert.equal(frame.min, null)
    assert.equal(frame.values[0], null)
  }
  assert.equal(selectFrame(index, 'wind', 0).min, 0)
  assert.equal(selectFrame(index, 'rain', 2).available, 1)
})

test('one measurement per coordinate with conflicting readings masked', () => {
  const a = location(1, 180)
  const b = location(1, -180)
  b.samples[0] = null
  b.samples[1].snow_in_h = 10
  const index = indexForecast(slider(a, b, location(1, 180), location(2, 2)))
  assert.equal(index.points.length, 2)
  assert.deepEqual(selectFrame(index, 'wind', 0).values, [0, 0])
  assert.deepEqual(selectFrame(index, 'snow', 1).values, [null, .1])
})

for (const key of Object.keys(layers)) {
  test(key + ' normalization uses fixed breakpoints and clamps only at the top', () => {
    const { stops } = layers[key]
    for (const [i, stop] of stops.entries()) assert.equal(normalize(stop, key), i / (stops.length - 1))
    assert.equal(normalize(stops[1] / 2, key), .1)
    assert.equal(normalize(10000, key), 1)
    assert.equal(normalize(null, key), null)
    assert.equal(normalize(-1, key), null)
  })
}

const point = x => ({ x, y: 0, radius: 4 })
const paint = (points, values) => raster(9, 1, points, { layer: 'wind', values })
const pixel = (buffer, i) => Array.from(buffer.slice(i * 4, i * 4 + 4))

test('corridor edges fade smoothly while the forecast color stays constant', () => {
  const pixels = paint([{ x: 0, y: 0, radius: 8 }], [25])
  const sample = x => pixel(pixels, x)
  assert.deepEqual(sample(0), sample(5))
  assert.ok(sample(0)[3] <= 153)
  assert.deepEqual(sample(7).slice(0, 3), sample(0).slice(0, 3))
  assert.ok(sample(5)[3] > sample(6)[3] && sample(6)[3] > sample(7)[3])
  assert.ok(sample(7)[3] > 0)
  assert.equal(sample(8)[3], 0)
})

test('overlap takes a normalized mean instead of adding intensity or opacity', () => {
  const pair = [point(1), point(5)]
  assert.deepEqual(pixel(paint(pair, [10, 40]), 3), pixel(paint([point(1)], [25]), 3))
  assert.deepEqual(pixel(paint(pair, [25, 25]), 3), pixel(paint([point(1)], [25]), 3))
  assert.deepEqual(pixel(paint(pair, [10, 40]), 1), pixel(paint([point(1)], [10]), 1))
})

test('nearest missing area and out-of-range cells are transparent, measured zero is visible', () => {
  const pixels = paint([point(0), point(3)], [0, null])
  assert.ok(pixel(pixels, 0)[3] > 0)
  assert.equal(pixel(pixels, 2)[3], 0)
  assert.equal(pixel(pixels, 3)[3], 0)
  assert.equal(pixel(pixels, 8)[3], 0)
  assert.ok(paint([point(1)], [null]).every(v => v === 0))
})

test('all 147 prefetched frames work without fetch or mutation of route decisions', t => {
  const spy = t.mock.method(global, 'fetch', () => assert.fail('Unexpected network access'))
  const plan = { slider: slider(location(1, 2)), recommendation: { route_id: 'route-2' },
    routes: [{ id: 'route-2', checkpoints: [{ risk: 'HIGH' }] }] }
  const before = structuredClone(plan)
  const index = indexForecast(plan.slider)
  for (const layer of Object.keys(layers)) {
    for (let hour = 0; hour <= 48; hour++) {
      const frame = selectFrame(index, layer, hour)
      assert.ok(raster(2, 2, [point(1)], frame)[3] > 0)
    }
  }
  assert.deepEqual(plan, before)
  assert.equal(spy.mock.callCount(), 0)
})
