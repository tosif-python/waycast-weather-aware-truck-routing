import assert from 'node:assert/strict'
import test from 'node:test'
import { planningError } from '../src/trip.js'

test('legacy 502 gives a retry action without suggesting a new destination', () => {
  const message = planningError({ error: 'tomtom_unavailable' }, 502)
  assert.match(message, /TomTom/)
  assert.match(message, /retry in a minute/)
})

test('separate address, routing and forecast interruptions', () => {
  for (const [operation, label] of [['geocoding', 'address lookup'], ['routing', 'truck routing'], ['forecast', 'weather lookup']]) {
    const message = planningError({ diagnostic: { operation, category: 'connection_reset' } }, 502)
    assert.ok(message.includes(label))
  }
})

test('upstream details never leak through generic errors', () => {
  const message = planningError({ error: 'private-url', diagnostic: { operation: 'private-url', category: 'connection_reset' } }, 502)
  assert.doesNotMatch(message, /private-url/)
  assert.match(message, /502/)
})

test('a certificate failure requests secure backend troubleshooting', () => {
  const diagnostic = { operation: 'routing', category: 'certificate_error' }
  assert.match(planningError({ diagnostic }, 502), /certificate access/)
})
