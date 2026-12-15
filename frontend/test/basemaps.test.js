// Isolated Leaflet tile lifecycle. The fake map rejects viewport or overlay changes.
import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { mountBasemap, styles } from '../src/basemaps.js'
import { indexForecast, selectFrame } from '../src/forecastData.js'

const vite = await createServer({ configFile: false, server: { middlewareMode: true, hmr: false },
  optimizeDeps: { noDiscovery: true }, appType: 'custom' })
after(() => vite.close())
const Switch = (await vite.ssrLoadModule('/src/BasemapSwitch.jsx')).default

function harness() {
  const map = Object.freeze({ center: Object.freeze([32, -96]), zoom: 9, selected: 'route-2',
    geometry: Object.freeze({}), checkpoints: Object.freeze({}), canvas: Object.freeze({}) })
  const layers = []
  const failures = []
  let dispose
  function tileLayer(url, options) {
    const layer = {
      url, options,
      on(events) { this.events = events },
      off(events) { assert.equal(this.events, events); this.events = null },
      addTo(target) { assert.strictEqual(target, map); layers.push(this) },
      remove() { assert.equal(this.events, null); assert.equal(layers.pop(), this) },
    }
    return layer
  }
  return {
    layers, failures, map,
    select(key) {
      dispose?.()
      dispose = mountBasemap(map, key, tileLayer, source => failures.push(source))
      assert.equal(layers.length, 1)
      return layers[0]
    },
    cleanup() { dispose() },
  }
}

test('keyboard-native controls default to Terrain with only one pressed mode', () => {
  const html = renderToStaticMarkup(React.createElement(Switch, { map: null }))
  assert.match(html, /role="group" aria-label="Basemap"/)
  assert.equal(html.match(/<button type="button"/g).length, 3)
  assert.equal(html.match(/aria-pressed="true"/g).length, 1)
  assert.match(html, /aria-pressed="true"[^>]*>.*Terrain<\/button>/)
  for (const label of ['Terrain', 'Satellite', 'Dark']) assert.ok(html.includes(label))
})

test('Stadia and fallback URLs, credits, and imagery sources stay attached', () => {
  const h = harness()
  for (const [key, spec] of Object.entries(styles)) {
    const { url, options } = h.select(key)
    assert.equal(options.attribution, spec.attribution)
    assert.match(options.attribution, /openstreetmap.org\/copyright/)
    assert.match(url, /^https:\/\//)
    assert.doesNotMatch(url, /\?|tomtom|api_key/i)
    if (key !== 'streets') {
      assert.match(url, /^https:\/\/tiles\.stadiamaps\.com\/tiles\//)
      assert.match(options.attribution, /Stadia Maps/)
      assert.match(options.attribution, /OpenMapTiles/)
    }
  }
  assert.match(styles.terrain.attribution, /Stamen Design/)
  for (const name of ['CNES', 'Airbus DS', 'PlanetObserver', 'Copernicus Data'])
    assert.ok(styles.satellite.attribution.includes(name))
  assert.match(styles.satellite.url, /alidade_satellite.*\.jpg$/)
  assert.match(styles.dark.url, /alidade_smooth_dark/)
  assert.equal(styles.streets.url, 'https://tile.openstreetmap.org/{z}/{x}/{y}.png')
  h.cleanup()
  assert.equal(h.layers.length, 0)
})

test('switches retain map, selected trip and forecast, with no planning or weather fetch', t => {
  const fetch = t.mock.method(global, 'fetch', () => assert.fail('Unexpected API call'))
  const h = harness()
  const hours = Array.from({ length: 49 }, (_, i) => new Date(Date.UTC(2031, 1, 1, i)).toISOString())
  const index = indexForecast({ anchor_utc: hours[0], hours, locations: [{ lat: 32, lon: -96,
    samples: hours.map((forecast_time, hour) => ({ forecast_time, wind_mph: hour })) }] })
  const plan = Object.freeze({ selected: h.map.selected, recommendation: 'route-1', hour: 24 })
  const initial = { ...h.map }
  const before = selectFrame(index, 'wind', plan.hour)
  for (const key of ['terrain', 'satellite', 'dark', 'terrain']) {
    const tile = h.select(key)
    assert.equal(tile.url, styles[key].url)
    for (const [key, value] of Object.entries(initial)) assert.strictEqual(h.map[key], value)
    assert.equal(h.map.selected, plan.selected)
    assert.deepEqual(selectFrame(index, 'wind', plan.hour), before)
    for (let hour = 0; hour <= 48; hour++) {
      assert.equal(selectFrame(index, 'wind', hour).values[0], hour)
    }
    assert.strictEqual(h.layers[0], tile)
  }
  h.cleanup()
  assert.equal(fetch.mock.callCount(), 0)
})

test('planner exposes native keyboard controls and preserves the three intervals', async () => {
  const Planner = (await vite.ssrLoadModule('/src/Planner.jsx')).default
  const html = renderToStaticMarkup(React.createElement(Planner))
  assert.match(html, /type="datetime-local" aria-describedby="zone"/)
  assert.match(html, /aria-label="Swap origin and destination"/)
  assert.match(html, /type="submit"/)
  assert.deepEqual(Array.from(html.matchAll(/type="radio"[^>]*value="(\d+)"/g), m => m[1]), ['10', '25', '50'])
})

test('ignore stale failures and partial coverage, report a whole failed batch', () => {
  const h = harness()
  const stale = h.select('satellite').events
  const events = h.select('dark').events
  stale.tileerror()
  stale.load()
  events.loading()
  events.tileerror()
  events.tileload()
  events.load()
  assert.deepEqual(h.failures, [])
  events.loading()
  events.tileerror()
  events.load()
  assert.deepEqual(h.failures, ['dark'])
  h.select('streets')
  assert.equal(h.layers[0].options.maxNativeZoom, 19)
  h.cleanup()
})
