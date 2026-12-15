export const zone = Intl.DateTimeFormat().resolvedOptions().timeZone
const two = n => String(n).padStart(2, '0')

export function localInput(d) {
  return [d.getFullYear(), two(d.getMonth() + 1), two(d.getDate())].join('-') +
    'T' + two(d.getHours()) + ':' + two(d.getMinutes())
}

export function offset(value) {
  const minutes = -new Date(value).getTimezoneOffset()
  if (!Number.isFinite(minutes)) return ''
  return 'UTC' + (minutes < 0 ? '−' : '+') + two(Math.floor(Math.abs(minutes) / 60)) + ':' + two(Math.abs(minutes) % 60)
}

export function tripRequest(fields, now = Date.now()) {
  const origin = fields.origin.trim()
  const destination = fields.destination.trim()
  const date = new Date(fields.departure)
  const load = Number(fields.load)
  const interval = Number(fields.interval)
  if (!origin || !destination || Math.max(origin.length, destination.length) > 250)
    throw Error('Enter both locations using up to 250 characters each.')
  if (origin.toLowerCase() === destination.toLowerCase())
    throw Error('Choose a different destination.')
  if (!Number.isFinite(+date) || localInput(date) !== fields.departure || +date <= now || date.getUTCFullYear() >= 9999)
    throw Error('Choose a valid future departure in your local time zone.')
  if (fields.load.trim() === '' || !Number.isFinite(load) || load < 0)
    throw Error('Enter cargo weight in pounds. Use 0 for an empty truck.')
  if (![10, 25, 50].includes(interval)) throw Error('Choose 10, 25 or 50 miles.')
  return { origin, destination, departure: date.toISOString().replace('.000Z', 'Z'),
    load_lb: load, interval_mi: interval }
}

const errors = {
  location_not_found: 'Address not found. Add a city, state or postal code.',
  same_location: 'Both addresses resolve to the same place. Change one location.',
  no_route_found: 'No truck route found. Try different endpoints.',
  tomtom_not_configured: 'Routing is unavailable. Check the backend configuration.',
  tomtom_unavailable: 'TomTom could not complete the request. Keep your trip details and retry in a minute.',
  tomtom_timeout: 'TomTom took too long to respond. Wait a minute and retry the same trip.',
  tomtom_malformed: 'TomTom returned invalid location or route data. Retry or report the trip to support.',
  tomtom_oversized: 'TomTom returned more data than the planner can process. Report this route to support.',
  tomtom_rejected: 'TomTom rejected the request. Check the addresses and departure time.',
  invalid_route_geometry_or_time: 'The route geometry or travel time could not be processed. Retry or report this trip.',
  open_meteo_unavailable: 'Weather data could not be retrieved. Retry in a minute.',
  open_meteo_timeout: 'The weather provider timed out. Retry or choose a wider checkpoint interval.',
  open_meteo_malformed: 'Weather data could not be read. Try planning again later.',
  open_meteo_oversized: 'The weather response was too large. Report this trip to support.',
  open_meteo_rejected: 'The weather service rejected the forecast request. Check the departure date and retry.',
  400: 'Check the addresses, load and departure time, then try again.',
  429: 'Provider request limit reached. Wait a few minutes before retrying.',
  503: 'Provider unavailable. Check backend access or try later.',
  504: 'Provider timed out. Try planning again.',
}

export function planningError(data, status) {
  const diagnostic = data?.diagnostic
  const operation = { routing: 'truck routing', geocoding: 'address lookup', forecast: 'weather lookup' }
  const name = Object.hasOwn(operation, diagnostic?.operation) ? operation[diagnostic.operation] : null
  if (name && ['permission_denied', 'certificate_error', 'tls_error'].includes(diagnostic.category))
    return 'Secure connection failed during ' + name + '. Ask support to check backend network and certificate access.'
  if (name && ['connection_reset', 'tls_interrupted', 'incomplete_read', 'compressed_body_error'].includes(diagnostic.category))
    return 'Connection interrupted during ' + name + '. Keep your trip details and retry in a minute.'
  if (typeof data?.error === 'string' && Object.hasOwn(errors, data.error)) return errors[data.error]
  return errors[status] || 'Trip planning failed (HTTP ' + status + '). Retry or report this status to support.'
}

const coordinate = (lat, lon) => Number.isFinite(lat) && Math.abs(lat) <= 90 &&
  Number.isFinite(lon) && Math.abs(lon) <= 180
const timestamp = value => typeof value === 'string' && Number.isFinite(Date.parse(value))
const measurement = value => value == null || (Number.isFinite(value) && value >= 0)

// Guard the values used by Leaflet and the date and number formatters.
function usableRoute(route) {
  const summary = route?.summary
  return typeof route?.id === 'string' && route.id.length > 0 &&
    Number.isFinite(route.distance_mi) && route.distance_mi > 0 &&
    Number.isFinite(route.duration_seconds) && route.duration_seconds > 0 && timestamp(route.eta) &&
    summary?.miles && measurement(summary.average_risk) && measurement(summary.unknown_miles) &&
    Object.values(summary.miles).every(measurement) &&
    Array.isArray(route.geometry) && route.geometry.length >= 2 &&
    route.geometry.every(p => Array.isArray(p) && coordinate(p[0], p[1])) &&
    Array.isArray(route.checkpoints) && route.checkpoints.length >= 2 &&
    route.checkpoints.every(p => coordinate(p?.lat, p?.lon) && timestamp(p.eta) &&
      Number.isFinite(p.miles) && (!p.weather || (timestamp(p.weather.forecast_time) &&
        [p.weather.wind_mph, p.weather.rain_in_h, p.weather.snow_in_h].every(measurement))))
}

export async function fetchPlan(trip, signal) {
  let response
  try {
    response = await fetch('/api/routes/plan/', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(trip), signal,
    })
  } catch {
    throw Error('Could not connect. Check the backend and your network, then retry.')
  }
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw Error(planningError(data, response.status))
  }
  if (!Array.isArray(data?.routes) || !data.routes.length || data.routes.length > colors.length ||
      typeof data.recommendation?.reason !== 'string' || !data.routes.every(usableRoute) ||
      new Set(data.routes.map(r => r.id)).size !== data.routes.length ||
      (data.recommendation.route_id !== null &&
        !data.routes.some(r => r.id === data.recommendation.route_id && r.summary.eligible)))
    throw Error('No usable route data received. Check the trip and retry.')
  return data
}

export const colors = ['#00D9EF', '#A855F7', '#FFB454']
export const risks = {
  LOW: ['Low', '#36d399'], MODERATE: ['Moderate', '#facc52'], HIGH: ['High', '#ff923e'],
  SEVERE: ['Severe', '#ff5366'], NO_TRAVEL: ['No travel', '#d62e89'], UNKNOWN: ['Unknown', '#99adbd'],
}
export const riskInfo = risk => risks[risk] ?? risks.UNKNOWN
export const miles = value => value == null ? '—' : value > 0 && value < .1 ? '<0.1' : value.toFixed(1)
export const duration = seconds => {
  const minutes = Math.floor(seconds / 60)
  return (minutes >= 60 ? Math.floor(minutes / 60) + 'h ' : '') + minutes % 60 + 'm ' + seconds % 60 + 's'
}
const formatter = new Intl.DateTimeFormat('en-US', {
  month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
})
export const localTime = value => formatter.format(new Date(value))
