// Synthetic response fragments for rendering tests only.
import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'

const vite = await createServer({ configFile: false, server: { middlewareMode: true, hmr: false },
  optimizeDeps: { noDiscovery: true }, appType: 'custom' })
after(() => vite.close())
const Comparison = (await vite.ssrLoadModule('/src/Comparison.jsx')).default
const Forecast = (await vite.ssrLoadModule('/src/Forecast.jsx')).default

function render(eligible, reason = 'Backend explanation', selectSecond = false) {
  const route = { id: 'route-1', distance_mi: 10, duration_seconds: 600, eta: '2031-04-01T12:10:00Z',
    summary: { eligible, complete: eligible, blocked: !eligible, average_risk: eligible ? 0 : null,
      miles: { LOW: eligible ? 10 : 0, NO_TRAVEL: eligible ? 0 : 10 }, unknown_miles: 0 } }
  const recommendation = { route_id: eligible ? route.id : null, reason }
  const routes = selectSecond ? [route, { ...route, id: 'route-2' }] : [route]
  return renderToStaticMarkup(React.createElement(Comparison, {
    plan: { routes, recommendation }, active: routes.at(-1).id,
  }))
}

test('selecting purple Route 2 leaves the recommendation badge on Route 1', () => {
  const [, first, second] = render(true, 'Test explanation', true).split('<article')
  assert.match(first, /aria-pressed="false"/)
  assert.match(first, /class="badge"/)
  assert.match(second, /card panel selected/)
  assert.match(second, /--line:#A855F7/i)
  assert.match(second, /aria-pressed="true"/)
  assert.doesNotMatch(second, /class="badge"/)
})

test('selected blocked route never appears as recommended', () => {
  const html = render(false)
  assert.match(html, /No eligible route/)
  assert.match(html, /No travel · Incomplete weather/)
  assert.doesNotMatch(html, /Recommended/)
})

test('single route preserves provider count and backend explanation', () => {
  const html = render(true)
  assert.match(html, /Recommended/)
  assert.match(html, /Backend explanation/)
  assert.match(html, /only 1 distinct truck route/)
  assert.match(html, /0.00/)
})

test('route names in explanations are readable and mileage totals accompany the bar', () => {
  const html = render(true, 'Shorter travel time than route-2.')
  assert.match(html, /Shorter travel time than Route 2/)
  assert.match(html, /class="distribution"/)
  assert.match(html, /10.0 mi/)
})

test('forecast markup exposes hour endpoints, UTC, visibility and missing coverage', () => {
  const hours = Array.from({ length: 49 }, (_, i) => new Date(Date.UTC(2030, 1, 1, i)).toISOString())
  const slider = { hours, anchor_utc: hours[0], locations: [{ lat: 40, lon: -74, samples: [] }] }
  const html = renderToStaticMarkup(React.createElement(Forecast, { slider, interval: 10 }))
  for (const label of ['Weather heatmap', 'Wind', 'Rain', 'Snow', 'UTC', 'Unavailable',
    'min="0"', 'max="48"', 'step="1"', 'type="range"', 'Previous forecast hour', 'Next forecast hour']) {
    assert.ok(html.includes(label), label)
  }
})
