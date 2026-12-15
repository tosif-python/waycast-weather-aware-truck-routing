import assert from 'node:assert/strict'
import { test } from 'node:test'
import { tripRequest, localInput, offset, fetchPlan, miles, duration, riskInfo } from '../src/trip.js'

const form = { origin: ' A ', destination: ' B ', departure: '2031-04-15T09:30', load: '0', interval: '25' }

test('a partial forecast is usable but malformed successful responses cannot reach the map', async t => {
  // Synthetic response for contract checks only.
  const eta = '2031-04-15T10:00:00Z'
  const route = {
    id: 'route-1', distance_mi: 1, duration_seconds: 60, eta,
    geometry: [[1, 2], [1, 2.01]],
    checkpoints: [{ lat: 1, lon: 2, miles: 0, eta: '2031-04-15T09:59:00Z', weather: null },
      { lat: 1, lon: 2.01, miles: 1, eta, weather: { forecast_time: eta, wind_mph: null } }],
    summary: { eligible: false, complete: false, blocked: false, unknown_miles: 1,
      average_risk: null, miles: { LOW: 0, MODERATE: 0, HIGH: 0, SEVERE: 0, NO_TRAVEL: 0 } },
  }
  const plan = { routes: [route], recommendation: { route_id: null, reason: 'Incomplete' } }
  t.mock.method(global, 'fetch', async () => Response.json(plan))
  assert.deepEqual(await fetchPlan({}), plan)
  for (const patch of [{ eta: 'invalid' }, { geometry: [null, null] },
    { checkpoints: [null, null] }, { summary: { miles: { HIGH: 'invalid' } } }]) {
    plan.routes = [{ ...route, ...patch }]
    await assert.rejects(fetchPlan({}), /No usable route/)
  }
  plan.routes = [route]
  plan.recommendation.route_id = route.id
  await assert.rejects(fetchPlan({}), /No usable route/)
  plan.recommendation = {}
  await assert.rejects(fetchPlan({}), /No usable route/)
})

test('cancelling an in-flight POST rejects without returning stale data', async t => {
  const controller = new AbortController()
  t.mock.method(global, 'fetch', (_, { signal }) => new Promise((_, reject) => {
    signal.addEventListener('abort', () => reject(signal.reason), { once: true })
  }))
  const pending = fetchPlan({}, controller.signal)
  controller.abort()
  await assert.rejects(pending)
})

test('local wall time becomes an explicit UTC instant with whole seconds', () => {
  const expected = new Date(2031, 3, 15, 9, 30)
  assert.equal(localInput(expected), form.departure)
  assert.match(offset(form.departure), /^UTC[+−]\d\d:\d\d$/)
  assert.deepEqual(tripRequest(form, 0), {
    origin: 'A', destination: 'B', departure: expected.toISOString().replace('.000Z', 'Z'),
    interval_mi: 25, load_lb: 0,
  })
})

for (const [key, value] of [['load', '-1'], ['load', ''], ['load', 'Infinity'], ['interval', '15'],
  ['origin', ' '], ['destination', 'a'], ['origin', 'x'.repeat(251)], ['departure', '2031-02-30T11:00'],
  ['departure', '2001-01-01T01:00']]) {
  test('reject invalid ' + key + ' ' + value.slice(0, 16), () => {
    assert.throws(() => tripRequest({ ...form, [key]: value }, Date.UTC(2030, 0, 1)))
  })
}

test('valid intervals and fractional load', () => {
  for (const interval of [10, 25, 50]) {
    const trip = tripRequest({ ...form, load: '30000.5', interval: String(interval) }, 0)
    assert.equal(trip.interval_mi, interval)
    assert.equal(trip.load_lb, 30000.5)
  }
})

test('daylight-saving gaps are rejected and the displayed offset matches the submitted instant', () => {
  const previous = process.env.TZ
  try {
    process.env.TZ = 'America/Chicago'
    assert.throws(() => tripRequest({ ...form, departure: '2030-03-10T02:30' }, 0))
    const departure = '2030-07-10T13:00'
    assert.equal(offset(departure), 'UTC−05:00')
    assert.equal(tripRequest({ ...form, departure }, 0).departure, '2030-07-10T18:00:00Z')
  } finally {
    if (previous === undefined) delete process.env.TZ
    else process.env.TZ = previous
  }
})

test('preserve small distances, seconds and unknown categories', () => {
  assert.equal(miles(.025), '<0.1')
  assert.equal(duration(12428), '3h 27m 8s')
  assert.equal(riskInfo(null)[0], 'Unknown')
})

test('relative POST forwards cancellation signal and no secrets', async t => {
  const controller = new AbortController()
  const trip = tripRequest(form, 0)
  t.mock.method(global, 'fetch', async (path, options) => {
    assert.equal(path, '/api/routes/plan/')
    assert.equal(options.signal, controller.signal)
    assert.equal(options.method, 'POST')
    assert.deepEqual(JSON.parse(options.body), trip)
    return Response.json({ error: 'location_not_found' }, { status: 422 })
  })
  await assert.rejects(fetchPlan(trip, controller.signal), /Address not found/)
})

test('rate limit and invalid success responses are actionable', async t => {
  const mock = t.mock.method(global, 'fetch', async () => new Response('', { status: 429 }))
  await assert.rejects(fetchPlan({}), /limit reached/)
  mock.mock.mockImplementation(async () => Response.json({ routes: [] }))
  await assert.rejects(fetchPlan({}), /No usable route/)
})
