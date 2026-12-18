# Waycast | Weather-Aware Truck Routing

Spotter AI assessment prototype. Do not use for driving decisions.

Waycast compares up to three distinct truck routes using arrival-time forecasts
and cargo weight. The interactive forecast is a separate view of the corridor.

[Open Waycast](https://waycast-production.up.railway.app/) |
[Health endpoint](https://waycast-production.up.railway.app/api/health/)

## Assessment scope and submission

Enter two locations, a local departure, cargo in pounds and a 10, 25 or
50 mile interval. Compare up to three genuine truck routes and inspect
ETA-based weather, risk mileage and the recommendation. The independent
0-48 hour timeline shows corridor wind, rainfall and snowfall forecasts.
The risk tables and sampling assumptions below describe the rules supplied
in the assessment session. The original PDF was unavailable for an independent
comparison.

The owner verified the Railway application on 16 December 2026. The GitHub
repository is public for assessment review. The required 5-10 minute Loom
walkthrough and final submission remain pending.

## Third-party notices

The [browser dependency notices](THIRD_PARTY_NOTICES.md) contain the upstream
copyright and licence texts for the packages bundled with Waycast. Vite copies
this file to `/assets/third-party-notices.txt` for the dashboard footer and
WhiteNoise. Keep it with distributed builds. Recheck the emitted modules,
versions and upstream notices when dependencies change. Map and weather
credits remain separate. These notices do not license Waycast itself.

## Architecture

- React, Material UI and React Leaflet render the planner, route comparison
  and canvas heatmap. Vite proxies relative `/api/` requests to Django locally.
- Django REST Framework validates the trip. Backend adapters resolve addresses
  and routes with TomTom and fetch hourly forecasts from Open-Meteo.
- A framework-independent Python engine samples the geometry, evaluates each
  arrival, aggregates miles and ranks eligible routes. No trip history is stored
  in SQLite. The local database holds Django auth and content type tables.
- The health endpoint requires no provider credentials. Automated tests use
  local fixtures or loopback HTTP. See the [work log](WORK_LOG.md) for evidence.

## Local setup

Run from the repository root in PowerShell with Python 3.12 and npm.
The verified environment used Python 3.12.10, Node.js 26.13.1 and npm 11.20.0.
Vite requires Node.js 20.19+ on the 20.x line or 22.12+. Python requirements
are bounded ranges. The audit used Django 5.2.20, DRF 3.17.2, pytest 9.2.0
and pytest-django 4.14.0.
For an existing installation, skip the first three commands. Fresh installs
use frontend/package-lock.json and require registry access.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci
.\.venv\Scripts\python.exe backend/manage.py check
.\.venv\Scripts\python.exe backend/manage.py migrate --noinput
.\.venv\Scripts\python.exe backend/manage.py migrate --check
.\.venv\Scripts\python.exe -m pytest backend
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

If the backend is already current and running on port 8001, skip its startup command.
For a fresh start, follow the masked prompt in [local live verification](#local-live-verification).
With TOMTOM_API_KEY already set in a dedicated backend shell, run

```powershell
.\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8001 --noreload
```

Start Vite in another terminal.

```powershell
npm.cmd --prefix frontend run dev
```

Open [the frontend](http://127.0.0.1:5173/). Both the
[direct endpoint](http://127.0.0.1:8001/api/health/) and
[proxied endpoint](http://127.0.0.1:5173/api/health/) should return
HTTP 200 with `{"status":"ok"}`. Click **Plan Routes** to submit the form.

## Configuration

.env.example lists backend process variables. Django does not load .env automatically.
Django generates a temporary local secret when DJANGO_SECRET_KEY is absent.
Keep TOMTOM_API_KEY server-side. Never use a VITE_ variable for secrets.
Local settings use DEBUG=False and allow loopback hosts only.

## Risk engine

The standard-library package in [backend/routing](backend/routing) runs without
Django, network access or a database.
The caller supplies provider geometry and ETA-aligned forecasts. Synthetic
inputs exist only in [automated tests](backend/tests).

### Risk scale

| Ordinal | Class | Wind (mph) | Rain (in/h) | Snow (in/h) |
| --- | --- | --- | --- | --- |
| 0 | Low | <25 | <0.10 | <0.5 |
| 1 | Moderate | 25 to <35 | 0.10 to <0.25 | 0.5 to <1 |
| 2 | High | 35 to <45 | 0.25 to <0.50 | 1 to <2 |
| 3 | Severe | 45 to <55 | 0.50 through 1 inclusive | 2 through 3 inclusive |
| 4 | No Travel | ≥55 | >1 | >3 |

For 35 ≤ wind < 45, loads above 40,000 lb raise wind risk to Severe.
For 45 ≤ wind < 55, loads above 30,000 lb raise it to No Travel.
Wind ≥55 always blocks travel. The maximum of adjusted wind, rain and snow
sets checkpoint risk. Zero load represents an empty truck.

### Calling the engine

1. Pass ordered `Vertex` objects to `geometry.checkpoints` with `departure`,
   `interval_mi` (10, 25 or 50) and optional `total_seconds`. Coordinates are
   latitude and longitude in degrees. Supply strictly increasing cumulative
   miles from zero at every vertex or omit all distances. In the latter case
   distances sum the shorter spherical arcs along the polyline (mean radius
   6371.0088 km, 1 mile = 1.609344 km). Remove duplicate consecutive points
   upstream. Antipodal neighbors have ambiguous paths and are rejected.
2. The origin and destination appear once each. Positions follow great-circle
   arcs between vertices. Elapsed seconds start at zero and cannot decrease.
   The final elapsed time or a positive total is required. ETAs interpolate
   by distance between surrounding known times. With only total duration this
   assumes constant speed across the route. All timestamps must be timezone-aware.
   Arithmetic and comparisons use UTC.
3. Call `recommendation.summarize(route_id, points, forecasts, load_lb=...)`.
   Provide one `risk.Weather` or explicit `None` per point, in order. Use
   `valid_at` equal to the ETA for point samples. Explicitly hourly samples
   use the hour-ending rule below. A mismatch counts as missing.
   Missing measurements use None, never zero. The interface
   accepts finite nonnegative numbers in the named units only. Convert provider
   units upstream. A bare number cannot reveal an incorrect source unit.
4. Each adjacent pair contributes its mileage difference once, including the
   last partial interval. **Implementation assumption:** assign the higher of
   the two endpoint risks to the entire segment. Unknown endpoints produce
   unknown miles unless a known No Travel condition already determines the
   maximum. Incomplete routes have no average and cannot be recommended.
   For complete routes the average is the sum of category miles times ordinal
   divided by total miles. This score is an assessment heuristic, not a probability.
5. Pass summaries with unique IDs to `recommendation.recommend`. Only complete
   routes without No Travel enter `ranked`. Ascending priority is Severe miles,
   High miles, weighted average, then elapsed seconds. Exact ties use the
   case-sensitive route ID. If none qualify, `best` is None and `reason`
   explains why. Eligibility does not establish driving safety.

Run `python -m pytest` using the project environment from the repository root.
Root pytest configuration includes both the domain suite and Django health tests.
See the [work log](WORK_LOG.md) for test results.

## Route planning API

POST JSON to `/api/routes/plan/`. Send origin and destination strings, a future
ISO 8601 departure with explicit UTC offset and whole seconds, numeric cargo
`load_lb` ≥ 0, and `interval_mi` of 10, 25 or 50. See the smoke test below.
The local API is unauthenticated. Bind only to loopback.

- [planning.py](backend/planning.py) validates the request, joins provider
  results, runs the risk engine and returns the ranked eligible IDs, winning reason,
  all route summaries, checkpoints and separate corridor forecasts.
  All coordinates are latitude then longitude, including geometry arrays.
- [TomTom adapter](backend/providers/tomtom.py) takes the first
  [geocoding result](https://docs.tomtom.com/geocoding-api/documentation/tomtom-maps/v1/geocode).
  Use precise addresses to reduce ambiguity. The [routing request](https://docs.tomtom.com/routing-api/documentation/tomtom-maps/v1/calculate-route)
  requests truck mode, UTC departure, a polyline, cumulative distance and time
  and up to two alternatives. Cargo only affects wind rules. Gross vehicle
  weight, dimensions and hazardous materials are unknown and omitted.
  Responses can contain fewer than three distinct paths. Deduplication compares
  ordered coordinates after collapsing adjacent repeats. Differently sampled
  paths over the same roads may still look similar.
- Direct trips expect one leg. Interpolate cumulative meters over spherical
  arc lengths between consecutive TomTom progress anchors. Endpoints must
  agree with summary meters and seconds. Without progress, scale the full
  polyline to the summary and use proportional elapsed time. Reject inconsistent
  anchors. Convert meters to miles using 1609.344 m/mi. Defensive limits are
  100 million meters and 365 days per route.
- [Open-Meteo adapter](backend/providers/open_meteo.py) requests
  [hourly forecasts](https://open-meteo.com/en/docs) in GMT. At ETA t use the
  UTC hour ending at H where H−1h < t ≤ H. Rain plus showers in mm divided by
  25.4 gives the liquid total for that hour. Snowfall in cm divided by 2.54
  gives fresh snow depth in inches, independent of water equivalent. These
  one-hour totals correspond to average inches/hour. Wind at 10 m is the
  instantaneous forecast at H in km/h divided by 1.609344. This proxy can be
  almost an hour later than arrival. No interpolation or backfilling.
  `forecast_time` preserves the provider instant in UTC, separate from ETA.
  Missing rows or null inputs remain unknown. Invalid units or broken arrays
  fail the upstream request. Coverage is capped at 16 calendar days including
  today and actual model coverage may be shorter.
- Slider hour 0 is the start of the UTC request hour. Hours 0–48 are inclusive.
  Each checkpoint's zero-based `slider_index` identifies a shared location in
  `slider.locations`. Its 49 samples align with `slider.hours`. A null sample
  means unavailable. The slider does not change the ETA-based recommendation.
  No weather grid outside sampled corridor points is implied.
- [HTTP client](backend/providers/http.py) uses verified HTTPS with Python's
  default proxy discovery and no redirects. Socket timeouts are 30 seconds for
  routing and six for geocoding and weather. These are per blocking operation,
  not total elapsed limits. For interrupted transfers, connection failures or
  HTTP 500/502/503/504, routing permits up to three identical attempts with
  1 s and 3 s backoff. Geocoding and forecasts retain one retry after 250 ms.
  Certificate verification and permission failures stop immediately.
  The client requests
  gzip, accepts identity responses and limits both wire and expanded bodies
  to 8 MB. A short Content-Length body triggers a retry before JSON parsing.
  Rate limits return 429 without
  immediate retry. Invalid requests return 400, unresolved trips 422, malformed
  upstream replies 502, missing credentials/access 503 and timeouts 504.
  Process-local Django cache keys use request digests. TTLs are 3600 seconds
  for geocoding, 120 for routing and 600 for forecasts. Unique coordinates
  are batched in groups of 20. Sequential batches can increase total latency.
  Django debug pages are disabled. Never log upstream URLs or raw exceptions.

### Local live verification

For a running `--noreload` backend, stop it with Ctrl+C before loading changes.
Skip this step for a fresh installation.

Use a network-enabled local PowerShell terminal at the project root.
Use a TomTom key with Geocoding and Routing access. Enter it only at the masked
prompt. This starts a separate backend on 8001 to avoid a stale 8000 process.
Keep this terminal dedicated to the backend and stop it with Ctrl+C.

```powershell
$secret = Read-Host "TomTom key" -AsSecureString
try {
    $env:TOMTOM_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
    .\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8001 --noreload
} finally {
    Remove-Item Env:TOMTOM_API_KEY -ErrorAction SilentlyContinue
    $secret.Dispose()
}
```

In another terminal, submit a real query. This consumes provider quota and
sends the entered locations to TomTom and corridor coordinates to Open-Meteo.

```powershell
$body = @{
    origin = 'Dallas, Texas, USA'
    destination = 'Houston, Texas, USA'
    departure = [DateTime]::UtcNow.AddHours(2).ToString("yyyy-MM-ddTHH:mm:ss'Z'")
    load_lb = 32000
    interval_mi = 25
} | ConvertTo-Json
$result = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8001/api/routes/plan/' -ContentType 'application/json' -Body $body -TimeoutSec 180 -ErrorAction Stop
$result.routes | Select-Object id,distance_mi,duration_seconds,eta
$result.routes[0].checkpoints[0] | ConvertTo-Json -Depth 4
$result.recommendation
$result.slider.hours.Count
```

Check for 1–3 distinct paths, plausible endpoints, total category miles plus
unknown miles equal to distance, actual timestamped samples, 49 slider slots
and exclusion of every blocked or incomplete route. A successful HTTP
response with missing forecasts does not verify complete weather coverage.

### Troubleshooting provider failures

Check the backend terminal for lines starting with `operation=`. On a cold
cache expect two geocoding operations followed by routing and forecast batches.
Only share these diagnostic lines and the local HTTP status. Never share keys,
provider URLs, environment dumps or raw tracebacks. A cached result skips HTTP.

- `status=None` means no upstream HTTP status was recorded. Check the category
  and numeric OS error for DNS, TLS, socket or permission failures.
- `category=HTTPError` reports the upstream HTTP status. A local 502 alone
  does not prove the upstream returned 502.
- `stage=body` after a 200 distinguishes an interrupted/oversized response from
  `stage=json` decoding failure or `stage=adapter` schema validation.
- If Python and PowerShell behave differently, run this in the backend shell
  before starting Django. It reports proxy presence, bypass and TLS version
  without printing a proxy URL or credentials. Keep certificate checks enabled.

```powershell
.\.venv\Scripts\python.exe -c "import ssl,urllib.request as u; print(ssl.OPENSSL_VERSION, 'HTTPS proxy configured', bool(u.getproxies().get('https')), 'TomTom bypass', u.proxy_bypass('api.tomtom.com'))"
```

### Long-route diagnostics

For an isolated Dallas to Salt Lake City request without restarting a running
server, open an interactive PowerShell terminal at the repository root.

```powershell
.\.venv\Scripts\python.exe backend/diagnose_trip.py
```

The command starts a short-lived Django client with its own empty local cache.
It uses a backend environment key if present, otherwise it prompts without
echo. It sends a single planning request in process for Dallas to Salt Lake
City, 32,000 lb, 25 mi, two hours ahead. Provider calls are real and consume
quota. It prints operation diagnostics and route counts. It does not update
either running service or test Vite. Only share the sanitized diagnostic lines.

For a separate test through the updated server and proxy, the server must
first load the changed code using the masked startup steps above. Set the smoke test
destination to `Salt Lake City, Utah, USA`, load to 32000 and interval to 25.
Generate a fresh future departure, then reuse exactly the same JSON for
the direct request and Vite comparison. A repeat within two minutes may
use cached routing. For a cold route test use a new departure minute.

```powershell
foreach ($port in 8001, 5173) {
    try {
        $plan = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:$port/api/routes/plan/" -ContentType 'application/json' -Body $body -TimeoutSec 180 -ErrorAction Stop
        $plan.routes | Select-Object id, distance_mi, duration_seconds, @{n='checkpoints'; e={$_.checkpoints.Count}}, @{n='complete'; e={$_.summary.complete}}
    } catch {
        $_.Exception.Response.StatusCode
        if ($_.ErrorDetails.Message) {
            $failure = $_.ErrorDetails.Message | ConvertFrom-Json
            $failure.error
            $failure.diagnostic | Select-Object operation, stage, category, upstream_status, attempts
        }
    }
}
```

Updated transport errors include only fixed diagnostic labels and numbers.
An upstream status of 200 with an incomplete body still fails. A null
upstream status means no response status was recorded. No provider URL,
body or exception text is forwarded. On exhaustion the UI keeps trip inputs
and suggests the appropriate next step. Do not infer a successful fix from
a cached response alone.

## Dashboard

The editable Dallas–Houston defaults (32,000 lb, 25 mi, departure roughly
two hours ahead) are input suggestions. No route request runs until submission.
The input uses browser-local wall time. The displayed offset is for the selected
date. A skipped daylight-saving hour is rejected. A repeated hour uses the
earlier occurrence. ETAs are local and original forecast times are UTC.

The React app sends relative requests to /api/routes/plan/ through Vite's
port 8001 proxy. A future static host must forward /api to Django. Credentials
stay in the backend process. Cancel aborts the browser fetch and ignores stale
responses. Server work may already be in progress. The client timeout is 180 s.
The app uses Material UI actions, alerts and progress indicators. Vite filters
MUI's server-component use-client directive warning for this browser-only build.

React Leaflet draws the original geometry. Solid lines indicate selection,
dashed lines alternatives. Only the selected route shows checkpoint markers.
A and B mark its first and last checkpoints. Inspection does not change the
backend recommendation. A ResizeObserver refits the map when its panel changes.
For basemap providers, attribution and local development limits see the tile sources below.
The initial view fits the contiguous US. It has no assumed endpoints. Route
cards include proportional mileage bars and keep all numeric risk totals.

### Manual dashboard acceptance

1. At desktop width (1440 px), submit the defaults and confirm the map fits
   all returned paths, comparison cards agree with the response and the
   recommendation stays fixed when choosing a different card.
2. Click a dashed path, toggle checkpoints, zoom and use Fit map. Inspect A,
   B and a checkpoint. Compare the local ETA, UTC timestamp, wind, rain and
   snowfall with the response. Check tile attribution remains visible.
3. At 820 and 390 px widths check for horizontal overflow, map resizing,
   readable popups, controls and route totals. Test Tab, Enter and arrow keys.
4. Try a past departure and negative weight. Cancel an in-flight plan, then
   submit another. Only the second result should appear.

## Corridor weather

Plan a trip and use the weather controls on the map or below it on narrow
screens. Select Wind, Rain or Snow, then use the slider, arrow keys or step
buttons. Home and End select hours 0 and 48. Changing layers preserves the
hour and shows the overlay. The eye button toggles visibility.

- Hour 0 is the backend's current UTC hour at planning time. All 49 positions
  display their actual UTC timestamps from `slider.hours`. This is independent
  of trip departure. Each frame compares all sampled corridors at one instant.
  Wind is a point forecast. Rain and fresh snow are preceding-hour totals
  expressed as average rates. Popups and recommendations use arrival forecasts.
- [Forecast data](frontend/src/forecastData.js) indexes the plan once. Exact
  coordinate duplicates are merged, including ±180° longitude. Identical
  readings count once. Conflicting readings are unknown. Missing, negative,
  nonfinite or mistimed measurements are unavailable for that layer and hour.
  Real zero is visible at the palest end of the scale. The readout covers
  available sample values across all routes, including those outside the viewport.
- Fixed color stops are linearly interpolated between successive thresholds.
  The last color saturates above the last stop. The displayed range is uncapped.
  Colors describe weather magnitude, independent of load and risk classification.

| Layer | Unit | Fixed legend stops |
| --- | --- | --- |
| Wind | mph | 0, 10, 25, 35, 45, 55+ |
| Rain including showers | in/h | 0, 0.02, 0.10, 0.25, 0.50, 1+ |
| Snowfall depth | in/h | 0, 0.1, 0.5, 1, 2, 3+ |

### Spatial assumptions

[Canvas rendering](frontend/src/forecastCanvas.js) uses a local Web Mercator
ground scale at each sample latitude. The support radius is 70% of checkpoint
spacing (7, 17.5 or 35 miles). This visual assumption allows neighboring samples
to overlap without extrapolating across the whole map. For squared distance
divided by squared radius q below 1, weight is (1−q)² / max(q, 10⁻¹²).
The value is the weighted sum divided by total weight. Opacity fades near
the outer edge according to the closest sample. Point count never determines
intensity. Cells outside all disks or closest to a missing sample are transparent.
This is an approximation between forecast points. It cannot resolve local
conditions, establish observed weather or guarantee driving safety.

The canvas sits above base tiles and below routes and markers. It ignores
pointer events, reuses projected points until the map moves or resizes, and
coalesces work with requestAnimationFrame. The grid targets at most about
250,000 cells per frame. Removing it releases listeners and pending redraws.
[Timeline state](frontend/src/Forecast.jsx) stays local to the forecast panel.
The timeline uses prefetched values without calling the planning endpoint.

### Forecast acceptance

Run these checks against a live plan.

1. At 1440, 820 and 390 px widths plan a trip, inspect the legend and confirm
   the timeline, zoom buttons, route labels, attribution and cards remain readable.
2. In Network filter by `/api/` and clear the log after planning. Switch all
   three modes. Step to hours 0, 24 and 48. Compare the UTC timestamps against
   the original response. Expect no further API requests. Basemap tiles may
   load when moving the map.
3. Check the eye button, layer buttons, keyboard arrows, Home/End and −/+ buttons.
   Dry hours may show uniform pale shading. A missing reading must leave a
   gap rather than imply calm or dry conditions.
4. Pan, zoom and fit. Verify alignment, select another route and open several
   checkpoint popups. Confirm the selected hour stays fixed on route selection,
   and moving the slider leaves arrival values, risk bars and recommendation intact.

## Midnight dashboard

Open [Waycast](http://127.0.0.1:5173/) with the backend on port 8001.
The desktop grid has a 296 px planner, a map, a forecast strip and route cards.
At narrower widths the sidebar shrinks, cards span the workspace and the
phone layout stacks the planner, map, legend and cards. The weather selector
moves below the map in narrow panels. Use the eye to toggle the forecast,
the pin to show or hide interior checkpoints and the fit control to reframe.
Popup **Arrival-time forecast** values stay tied to the trip ETA.

### Tile sources and terms

- Default [Stamen Terrain](https://docs.stadiamaps.com/map-styles/stamen-terrain/)
  supplies relief, roads and labels. [Alidade Satellite](https://docs.stadiamaps.com/map-styles/alidade-satellite/)
  supplies actual aerial/satellite imagery with contextual labels.
  [Alidade Smooth Dark](https://docs.stadiamaps.com/map-styles/alidade-smooth-dark/)
  supplies dark streets. Each raster layer registers its own provider and
  contributor attribution with Leaflet. No image backgrounds or API secrets
  are bundled.
- Stadia documents [keyless local browser development](https://docs.stadiamaps.com/authentication/)
  on localhost and 127.0.0.1, including satellite. Keep browser referrers
  enabled. Strict local rate limits apply and requests can return 429.
  This is not a production entitlement. Check [service terms](https://stadiamaps.com/terms-of-service/)
  and [plan limits](https://stadiamaps.com/pricing/) before hosting. Production
  requires appropriate authentication and licensing. Do not assume that a
  free account includes production satellite or commercial rights.
- A failed tile batch with no successful tiles switches to the existing
  [OpenStreetMap street layer](https://operations.osmfoundation.org/policies/tiles/).
  A single missing tile in a successful batch does not switch styles. The
  fallback never cycles through providers. Reselect a style to try again.
  Browser tile requests reveal viewed areas to the respective service.
  Use normal interactive loads and browser caching only. No proxying, scraping,
  bulk downloads or offline tile packs.

### Manual visual approval

1. At 1440, 1024, 820 and 390 px widths, check the controls, source credits,
   timeline endpoints, popup content and six mileage totals. Verify that text
   wraps without horizontal overflow. Confirm the imagery credits on Satellite.
2. Plan a trip, select an alternative, pan and zoom, then select Rain and +24h.
   Cycle Terrain → Satellite → Dark → Terrain. Confirm the viewport, chosen
   route, checkpoints, forecast layer, time and recommendation stay fixed.
3. Use Tab and Enter/Space for switches, map buttons and cards. Check keyboard
   focus, popup accessibility, slider arrows and Home/End. Inspect the Network
   panel for no additional /api/ calls while switching modes. Tile traffic
   is expected. Confirm the fallback by temporarily blocking only the Stadia
   tile host in browser DevTools, then unblock it and reselect Terrain.

## Railway single-service deployment

After approval, create one service from the repository root with the
[Dockerfile builder](https://docs.railway.com/builds/dockerfiles). Leave build,
start and pre-deploy overrides empty. Use one replica. Generate a public domain
under Networking and target the automatically assigned port. Set the HTTP
[health check](https://docs.railway.com/deployments/healthchecks) to
`/api/health/` including the trailing slash. Keep automatic deployments off
until release approval.

| Runtime variable | Value |
| --- | --- |
| DJANGO_SECRET_KEY | Stable private random value of at least 50 characters |
| TOMTOM_API_KEY | Private key with Geocoding and Routing access |
| DJANGO_ALLOWED_HOSTS | Exact generated public hostname followed by `,healthcheck.railway.app` |
| DJANGO_TRUST_PROXY | `1` behind the Railway HTTPS edge |

Use the actual [RAILWAY_PUBLIC_DOMAIN](https://docs.railway.com/variables/reference)
value without a scheme, path, port or wildcard. Update the allowlist if the
domain changes. Railway assigns PORT. Gunicorn binds to 0.0.0.0 on that port.
The image sets DJANGO_SETTINGS_MODULE=config.production. Supply secrets only
in service variables, never in Docker build arguments or Vite variables.

The Node stage builds React. Only dist is copied into the Python runtime.
Startup migrates ephemeral SQLite and starts Gunicorn as a non-root user.
WhiteNoise serves the same-origin assets. The [Railway edge](https://docs.railway.com/networking/public-networking/specs-and-limits)
sets X-Forwarded-Proto to https. With the probe hostname allowed, only the
exact health path skips Django's HTTPS redirect on allowed hosts.
Verify public HTTPS, health, static files and live planning after deployment.
Register the public hostname with Stadia and verify Satellite rights separately.
The owner resolved an initial startup failure by removing the custom start
command. Keep this override empty so the Dockerfile starts the service.

## Render alternative and shared production settings

[render.yaml](render.yaml) defines one Python web service with automatic
deployments off. Applying a Blueprint can create a service. Render is an untested alternative.

- The build installs [Linux dependencies](backend/requirements-production.txt),
  checks consistency, runs npm ci with the lockfile and builds React without
  the two backend secrets in the npm environment. Django serves the uncached
  index at / and WhiteNoise serves /assets/ directly from frontend/dist/assets.
  Vite emits the assets, so collectstatic is unnecessary. Missing API paths
  remain 404. The same relative /api/ URLs work without cross-origin access.
- Set DJANGO_SETTINGS_MODULE=config.production. Provide TOMTOM_API_KEY as a
  private environment value and a stable random DJANGO_SECRET_KEY of at least
  50 characters (generated once by the Blueprint). DJANGO_ALLOWED_HOSTS must
  list exact comma-separated hostnames including the assigned Render hostname
  and any custom health-check domain. No schemes, wildcards or ports.
- Enable DJANGO_TRUST_PROXY=1 only behind an edge that replaces untrusted
  X-Forwarded-Proto headers. Verify this and HTTPS redirects before public use.
  Forwarded host headers are not trusted. HSTS lasts one hour on the current
  host. Django warnings W005 and W021 remain visible until subdomain coverage
  and preload suitability are established. Do not enable preload by default.
- The startup command migrates SQLite, then starts Gunicorn on PORT. SQLite
  is ephemeral and no trip history is required. One worker shares four threads,
  process-local cache and rolling quota limits. No persistent database needed
  for this demo. Revisit storage and shared counters before scaling.
- Planning is anonymous, JSON-only and uses no cookie credentials. Standard
  Django CSRF middleware is enabled. DRF anonymous views do not require a
  CSRF token. A separate guard rejects foreign Origin and cross-site browser
  requests. Headerless API clients remain supported. Add authentication and
  revisit CSRF before adding session-backed actions.
- Demo limits across all visitors are 6 planning POSTs/minute and 100/day.
  Actual upstream attempts including retries are limited to 20/minute and
  200/day for TomTom, 40/minute and 500/day for Open-Meteo. Cache hits skip
  upstream counts. Limits return 429 and reset on worker restart. Provider
  billing units can differ from HTTP counts. Configure durable edge controls
  and account quotas before broader use. Gunicorn access logs are disabled.
  Keep platform request logs free of secrets and disable debug logging.
- Register Stadia domains and verify Origin/Referer, Satellite entitlement,
  TomTom rights and forecast usage terms. The referrer policy is
  strict-origin-when-cross-origin. Weather attribution links to Open-Meteo
  and CC BY 4.0. The hosted results below apply to Railway.

### Local production checks

After building the frontend, in a dedicated PowerShell window at the project
root run the following. The temporary random values are for offline checks
only. Close this window afterwards. No provider call is made.

~~~powershell
.\.venv\Scripts\python.exe -m pip install whitenoise==6.12.0
$env:DJANGO_SETTINGS_MODULE = 'config.production'
$env:DJANGO_ALLOWED_HOSTS = 'localhost,127.0.0.1'
$env:DJANGO_SECRET_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(54))"
$env:TOMTOM_API_KEY = [guid]::NewGuid().ToString('N')
.\.venv\Scripts\python.exe backend/manage.py check --deploy
.\.venv\Scripts\python.exe backend/smoke_production.py
~~~

## Final QA | 16 December 2026

### Local checks

Both runs passed 216 backend and 45 frontend tests (261 per run). These
include two new checks for identical geocoded endpoints. The Vite build,
Python dependency check and production WhiteNoise smoke passed, including
six asset references, health, invalid POST and missing API route. Deployment
checks reported W005 and W021. See the HSTS rationale above and the
[work log](WORK_LOG.md) for commands and timing.

### Owner's manual browser verification on Railway (16 December 2026)

The owner visually inspected the responsive dashboard at 320 px, 400 px,
768 px, 1024 px and desktop widths. The owner also verified Tab navigation
and visible keyboard focus, then confirmed that the existing Fit Routes
control brought the planned routes back into view after panning away.

The dashboard loaded and health returned {"status":"ok"}. Dallas to Houston
returned three routes with 33/33 forecast locations covered. Denver to Grand
Junction returned three with 45/45 covered. The owner checked route comparison,
distance, duration, ETA, risk, recommendation, selection, a Moderate checkpoint
and its arrival forecast, all three basemaps, all weather layers and
the 0-48 hour timeline. Stadia domain
authentication and authorized trial access resolved the Satellite upgrade notice.

### Availability and verification limits

Railway uses limited trial resources. The owner reports that the Stadia Maps
Professional trial expires on **30 December 2026**. Satellite imagery may
become unavailable afterwards. Provider availability, licence eligibility,
quotas, weather conditions and route alternatives can change. Review access
before demonstrating the application.

No live provider calls were repeated in final QA. Docker and Podman were
unavailable locally. Headless Chrome returned no layout data at 320 px.
The automated browser run stopped before 400 px, 768 px, 1024 px and desktop
widths. It produced no keyboard, visual or network trace results. The owner's
manual checks are separate from the 261 automated tests in each run.

Recorded assessment time is 164 minutes of 960, including a three-minute
final QA allocation. The separate readiness review and unlogged manual work
including hosting and recording must also be counted.
