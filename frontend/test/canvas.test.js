// Mocked Leaflet viewport and canvas. No browser or network required.
import test from 'node:test'
import assert from 'node:assert/strict'
import { mountForecast } from '../src/forecastCanvas.js'

test('redraws coalesce, reuse projections, invalidate on movement and release resources', t => {
  let callback, listener, projections = 0, removed = false
  const images = []
  const canvas = {
    style: {}, setAttribute() {}, remove() { removed = true },
    getContext: () => ({ putImageData(image) { images.push(image.pixels) } }),
  }
  const globals = {
    document: { createElement: () => canvas },
    ImageData: class { constructor(pixels) { this.pixels = pixels } },
    requestAnimationFrame(fn) { assert.equal(callback, undefined); callback = fn; return 1 },
    cancelAnimationFrame(id) { assert.equal(id, 1); callback = undefined },
  }
  for (const [key, value] of Object.entries(globals)) {
    const original = global[key]
    global[key] = value
    t.after(() => original === undefined ? delete global[key] : global[key] = original)
  }
  const map = {
    options: { crs: { scale: z => 256 * 2 ** z } },
    getZoom: () => 9, getSize: () => ({ x: 30, y: 20 }),
    getPane: () => ({ appendChild: el => assert.equal(el, canvas) }),
    containerPointToLayerPoint: () => ({ x: 0, y: 0 }),
    latLngToContainerPoint() { projections++; return { x: 15, y: 10 } },
    on(events, handler) { listener = { events, handler } },
    off(events, handler) { assert.deepEqual(listener, { events, handler }); listener = null },
  }
  function flush() { const fn = callback; callback = undefined; fn() }
  const overlay = mountForecast(map, [{ lat: 40, lon: -74 }], 25)
  overlay.update({ values: [0], layer: 'wind' })
  overlay.update({ values: [null], layer: 'wind' })
  flush()
  assert.ok(images[0].every(x => x === 0))
  overlay.update({ values: [.1], layer: 'rain' })
  flush()
  assert.ok(images[1].some(x => x > 0))
  assert.equal(projections, 1)
  listener.handler()
  flush()
  assert.equal(projections, 2)
  listener.handler()
  overlay.remove()
  assert.equal(callback, undefined)
  assert.equal(listener, null)
  assert.ok(removed)
})
