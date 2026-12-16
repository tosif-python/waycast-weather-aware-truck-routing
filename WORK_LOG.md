# Work log

Budget is four days and 16 work hours maximum.

## 2026-12-15 · Phase 1 · approximately 5 minutes (15:55–16:00 PKT)

- Checked Python 3.12.10, Node.js 26.13.1, npm 11.20.0 and Git 2.56.1.
- Initialized local main branch, .venv, manifests, ignore rules and empty secret placeholders.
- Created React status page, Vite proxy, Django REST health view and two pytest cases.
- npm registry returned EACCES and PyPI access failed with WinError 10013.
  Installed React and React DOM 19.3.1 and Vite 8.4.1 from local cache.
  Material UI, Emotion, Leaflet and React Leaflet remain uninstalled.
  A complete frontend lockfile is pending.
- Passed Vite build and Python compileall. Vite served / and /src/main.jsx with HTTP 200.
- Django check and runserver failed on missing Django. Pytest could not start.
  Proxied GET /api/health/ returned 502 with the backend offline.
- Resume Phase 1 with registry access or an offline dependency bundle.
  Follow README setup, rerun checks and verify both health URLs.
  No route, map, forecast or scoring features implemented.

## 2026-12-15 · Phase 1 verification · 16:05–16:08 PKT

The user completed the manual installs. No packages were reinstalled during
verification. The earlier dependency and proxy blockers are resolved.

- Django 5.2.20, DRF 3.17.2, pytest 9.2.0 and pytest-django 4.14.0.
- React and React DOM 19.3.1, Vite 8.4.1, MUI 7.0.0, Emotion React and
  Styled 11.14.0, React Leaflet 5.0.0 and Leaflet 1.9.4.
- Both passes succeeded for pip check and npm ls --all. Lockfile v3 matched
  both manifest sections and all eight installed direct versions.
- Configured local SQLite and enabled Django auth and contenttypes.

| Check | Pass 1 | Pass 2 |
| --- | --- | --- |
| Django system check | 0 issues | 0 issues |
| Migrations | 14 applied | 0 pending |
| Pytest GET and POST cases | 2 passed in 0.28s | 2 passed in 0.25s |
| Vite production build | 161 ms | 153 ms |
| Direct and proxied health | Both 200, status ok | Both 200, status ok |
| Preview HTML and React module | Both 200 | Both 200 |

Started Django on 127.0.0.1:8000 and reused the running Vite server on
127.0.0.1:5173. Headless Edge failed and Chrome timed out, so the rendered
Connected label remains unverified. The HTTP checks used the real local API.

Confirmed empty credential placeholders and ignore rules for local env files,
SQLite, private key files and .npmrc. No external API calls or Phase 2 work.
Approximate logged project time is 8 minutes, excluding manual installation.

## 2026-12-15 · Phase 2 · 16:10:25–16:14:24 PKT through verification

Elapsed through the second final pass was 3 min 59 s. Allowing for final
documentation, reserve the full 15:55–16:15 PKT window (20 min) against the
16-hour budget. This includes both phases, verification, manual setup between
sessions and gaps. Manual effort was not separately timed. The window leaves
15 h 40 min assuming no additional work outside it.

Implemented framework-independent validation, ordinal risk and load rules,
polyline sampling, UTC ETA interpolation, distance-weighted summaries and
deterministic recommendations. Assumptions include higher endpoint risk per
segment, proportional time between anchors, unknown weather excluded from
ranking, and route ID as final tie-breaker. See README for the full contract.

An initial root pytest run skipped two Django tests. Moving pytest.ini to
the repository root fixed discovery. The isolated domain suite passed all
135 tests in 0.12 s without the Django plugin. All fixtures are synthetic.

| Final verification | Pass 1 | Pass 2 |
| --- | --- | --- |
| Django system checks | 0 issues | 0 issues |
| Pending migrations | 0 | 0 |
| Pytest including health tests | 137 passed in 0.39 s | 137 passed in 0.33 s |
| Vite build | 125 ms | 124 ms |

No live provider data was tested. API integration and the routing UI remain
pending. No deployment or publication.

## 2026-12-15 · Phase 3 · 16:18:34–16:24:04 PKT through final verification

Reviewed the actual domain, server, frontend and tests. Baseline was 137 passed
in 0.36 s. The original equality rule could not directly consume hourly data.
Kept it for point forecasts and added explicit hourly matching. Reconciled route
totals with geometry using cumulative progress or whole-route scaling.
Disabled Django debug pages and retained the original 137 tests unchanged.

The main .git directory refused index.lock creation. Reviewed the checkpoint
file list and credential scan (the settings hit was an environment lookup).
Created and verified an isolated local Git checkpoint in .offline/phase2.bundle,
commit 64b0e410801077a75f2d48b96a8b494abbac7a1e. The main branch remains
uncommitted. No credentials were included.

Implemented TomTom geocoding and direct truck routes, Open-Meteo hourly
conversion, UTC hour-ending matching, separate 49-slot corridor series,
cached bounded-retry HTTP and POST /api/routes/plan/. See README for contracts,
assumptions, provider limits and manual smoke commands.

| Verification | Pass 1 | Pass 2 |
| --- | --- | --- |
| Django system checks | 0 issues | 0 issues |
| Pending migrations | 0 | 0 |
| Pytest | 176 passed in 0.44 s | 176 passed in 0.41 s |
| Vite build | 117 ms | 116 ms |

39 new tests use mocked providers. Live Open-Meteo failed with
open_meteo_unavailable. TCP checks for both provider hosts failed with
PermissionError 13. No TomTom credential was configured. No authenticated
TomTom request or live end-to-end result. No dashboard, publishing or deployment.

Phase 3 took 5 min 30 s through verification. For budgeting reserve the full
15:55–16:25 PKT window including documentation, gaps and manual setup between
sessions (30 min total, 15 h 30 min remaining if no work occurred outside the
window). Manual time was not measured separately.

## 2026-12-15 · Phase 3 transport investigation · 16:54:42–16:58:44 PKT

User reported successful direct TomTom geocoding and three truck routes via
PowerShell. Reproduced HTTP 502 tomtom_unavailable after 57.422 s on the
original port 8001 --noreload server. Both same-city controls returned 422
same_location in 31 ms, consistent with successful cached geocoding. The
original exception category was discarded. This strongly implicates the
routing transport, but does not identify the precise failure. A normal timeout,
oversize response and invalid JSON have different error codes. Codex Python
reported no configured proxy, OpenSSL 3.0.16 and WinError 10013 for both hosts.
The user's backend runs separately and can have different network settings.

Verified repeated query parameters over loopback. Fixed bounded reads accepting
truncated Content-Length payloads, added gzip with wire/expanded size checks,
increased routing socket timeout and added redacted per-attempt diagnostics.
No evidence yet that the reproduced short-read bug caused the original 502.
The old process was still listening after verification. Restart and a new
live POST are required. See README for the exact commands.

| Check | Pass 1 | Pass 2 |
| --- | --- | --- |
| pip check, npm ls, Django check and migration checks | passed | passed |
| Pytest (176 existing plus 10 transport cases) | 186 passed, 0.51 s | 186 passed, 0.52 s |
| Frontend build | 157 ms | 113 ms |

Reserve 15:55–17:00 PKT including manual verification and gaps (65 minutes,
14 h 55 min left if all work falls within that window). Phase 4 remains paused.

## 2026-12-15 · Live retest · 17:10–17:11 PKT

Restarted backend on port 8001 (user-managed). Health 200. Dallas to Houston,
32,000 lb cargo, 25-mile spacing, departure 14:10:54 UTC. Live POST 200 in
5.985 s. Three distinct geometries measured 384460, 441044 and 497271 meters,
with durations 12429, 15689 and 19349 seconds. All 37 checkpoints matched
the corresponding slider forecasts. Zero unknown miles or distance mismatch.
Route 1 won on time after equal risk metrics. Identical repeat 200 in 0.187 s
(cache eligible). Verified ETAs, UTC hour alignment, Low classifications and
33 × 49 complete samples. Earlier 502 did not recur. Its exact cause remains
unconfirmed. Reserve 15:55–17:12 PKT including gaps (77 minutes, 14 h 43 min
remaining if all work occurred in this window). No Phase 4 work.

## 2026-12-15 · Phase 4 · 17:19:37–17:28:09 PKT through verification

Elapsed 8 min 32 s through the second pass. Reserve 15:55–17:29 including
documentation, gaps and manual setup (94 minutes, 14 h 26 min remaining
assuming no separate work outside the window).

Built the Waycast React dashboard with Material UI, local-time input and UTC
conversion, validation, cancellation and stale-response handling. Added the
React Leaflet map, keyboard-selectable route cards, risk breakdowns and
forecast popups. Switched the Vite proxy to port 8001. No backend files or
existing tests changed. The interactive weather layer remains out of scope.

Live request via the frontend helper in Node and the Vite proxy returned HTTP
200 for Dallas–Houston, 32,000 lb, 25 mi, 14:25 UTC. Routes had 11, 12 and
14 checkpoints and complete weather. Route 1 was recommended on duration.
Slider data had 33 locations and 49 hours. The preview and proxied health
check returned 200. Production asset scan found no TomTom key variable or
TomTom API hostname.

| Verification | Pass 1 | Pass 2 |
| --- | --- | --- |
| Django system check | 0 issues | 0 issues |
| Backend Pytest | 186 passed, 0.50 s | 186 passed, 0.50 s |
| Node tests including server-rendered comparison cards | 17 passed | 17 passed |
| Vite production build | exit 0 | exit 0 |

Headless Chrome and Edge exposed debugging ports but page evaluation timed
out on both. Desktop/mobile appearance, map tiles and in-browser interactions
remain unverified. No screenshots. Manual acceptance steps are in README.
No deployment, publication or Phase 5 work.

## 2026-12-15 · Phase 5 · 17:35:38–17:44:31 PKT through verification

Elapsed 8 min 53 s through the second pass. Reserving 15:55–17:45 including
manual checks, documentation and gaps gives 1 h 50 min total and 14 h 10 min
remaining if all work occurred inside that window.

The user confirmed the Phase 4 desktop map and route comparison before this
phase. Added the Wind, Rain and Snow Canvas overlay, 49-position UTC timeline,
visibility and step controls, fixed legends, mileage bars, readable route names
and an initial US viewport. No backend or dependency changes. The README
documents the 70% sampling radius, normalized weights, gaps and forecast limits.
An initial Windows module resolution collision was fixed by renaming the data
module and using explicit extensions. Canvas stacking is above tiles and below
paths. Playback was omitted in favor of direct keyboard and step controls.

The Vite proxy returned HTTP 200 for Dallas to Houston, 32,000 lb, 25-mile
intervals, departure 14:41 UTC. Three routes, 37 checkpoints, 33 locations
and 49 timestamps from 15 Dec 12:00 to 17 Dec 12:00 UTC. All 1,617 samples
had wind, rain and snow. Wind ranged from 0.93 to 20.44 mph. Rain and snow
were zero throughout this response. The Node raster check processed all
147 frames with no further fetch calls. Routes and recommendation were
unchanged (Route 1 on duration). This check did not simulate browser clicks.

| Check | Pass 1 | Pass 2 |
| --- | --- | --- |
| Django system check | 0 issues | 0 issues |
| Backend Pytest | 186 passed, 0.59 s | 186 passed, 0.55 s |
| Frontend Node tests | 31 passed | 31 passed |
| Production build | 258 ms | 246 ms |

All 203 prior tests retained, 14 new cases. Headless Chrome and Edge timed
out on page evaluation. Mobile capture returned an internal browser error.
No screenshots. Phase 5 desktop/mobile rendering, popups, layer interaction
and browser Network checks remain manual. No deployment or publication.

## 2026-12-15 · Long-route investigation and recovery

17:52:43–17:57:13 PKT through checks, resumed 21:38:55 PKT. Both direct and
proxied health checks returned 200. Live cases used the original server,
Dallas origin, 32,000 lb and departure 2026-12-15T14:52:00Z.

| Destination | Port | Interval | Result | Seconds | Checkpoints |
| --- | --- | --- | --- | --- | --- |
| Houston | 5173 | 25 mi | 200 | 5.625 | 37 |
| Salt Lake City | 8001 | 25 mi | 502 tomtom_unavailable | 19.578 | unavailable |
| Salt Lake City | 5173 | 25 mi | 200 | 24.813 | 176 |
| Fort Worth | 5173 | 10 mi | 200 | 4.453 | 15 |
| Salt Lake City repeat | 8001 | 25 mi | 200, cache eligible | 0.781 | 176 |
| Salt Lake City | 5173 | 50 mi | 200, routing cache eligible | 9.578 | 91 |

All successful responses contained three complete routes. The long trip had
17,383, 16,680 and 19,683 vertices and 58, 52 and 66 checkpoints at 25 miles.
172 unique sites require nine batches of up to 20. At 50 miles 87 sites
require five. All 49 slots were present per site. The longest ETA was
83,748 s after departure, within the requested forecast window. Mile totals
and checkpoint counts matched. No evidence implicated the 180 s client
timeout, 30 s routing socket timeout, 8 MB limit or geometry validator.
The original code mapped TomTom transient HTTP and transport exceptions
to the same 502. No original console lines were available to determine
geocoding vs routing, upstream status or exact exception.

Added a bounded third routing attempt with backoff, sanitized failure
metadata and targeted UI messages. Kept all route, cargo and weather rules.
Mocked retry and long geometry regressions plus frontend error tests added.
Two passes retained 217 tests and added 15. Backend 197 passed (0.89/0.91 s),
frontend 35 passed (0.439/0.432 s), Vite 240/237 ms. Django and migration
checks clean twice. Both ports still healthy on resume. The running Python
process started at 17:09, before edits. Restart and a cold live retest of
the patch are pending. No publication or deployment.

Reserve 15:55–17:58 plus 21:38–21:40 PKT (125 min, 13 h 55 min remaining).
The intervening idle gap is excluded. Additional independent manual work
outside these windows would reduce the balance.

## 2026-12-15 · Restart-free investigation · 21:41–21:44 PKT

Reviewed changes and confirmed the port 8001 process still dates from 17:09.
Both health endpoints returned 200. Same-city controls returned the expected
422 same_location for Dallas and Salt Lake City, isolating geocoding before
the routing request. New departure 18:41 UTC, 32,000 lb and 25 mi via Vite
returned 200 in 13.015 s. Route lengths were 1415.38, 1266.63 and 1609.51 mi.
The 58, 52 and 66 checkpoints were complete. All 172 × 49 forecast slots
were present. Route 1 was recommended. This run used the pre-patch process.

Added backend/diagnose_trip.py for a cold in-process test without server
restart. Verified the command's success and sanitized permission-error paths
with mocks. Direct Codex TCP access to both providers still failed with
WinError 10013. This restriction does not diagnose the earlier live 502.
No original provider log or live patched result available. No services
restarted and no existing tests changed. Reserve 128 minutes cumulative
including this window, leaving 13 h 52 min subject to prior accounting.

## 2026-12-15 · Phase 6 · 22:24:39–22:35:05 PKT through verification

Inspected the frontend and Git before editing. The main repository had no
commits and the existing project files were untracked. Baseline Django check
clean, 197 backend tests and 35 frontend tests passed, build 329 ms.

Implemented a midnight dashboard with a fixed desktop planner, responsive
map controls, high-contrast routes, a compact timeline and six-category
comparison cards. Updated the checkpoint forecast label. The heatmap retains
its existing values, interpolation and thresholds with a brighter cool palette.
Reviewed Stadia local development, terms, attribution and rate limits plus the
OSM tile policy (linked in README). Added a tile-only switch with Terrain,
Satellite and Dark styles and OSM fallback. No backend or dependency changes.

Live Vite POST for Dallas to Houston returned 200 with departure 19:32 UTC,
three routes, 11/12/11 checkpoints, 22 forecast sites and 49 hours. All routes
had complete arrival weather. Route 1 won on time. A Node check using this live
payload with a mocked tile adapter processed 441 mode/layer/hour combinations
without another fetch or plan mutation. This was not a browser network trace.

| Final check | Pass 1 | Pass 2 |
| --- | --- | --- |
| Django system check | 0 issues | 0 issues |
| Backend Pytest | 197 passed in 0.90 s | 197 passed in 0.88 s |
| Frontend Node | 40 passed in 0.81 s | 40 passed in 0.82 s |
| Vite production build | 240 ms | 236 ms |

Five new tests cover semantic controls, provider credits, state preservation,
fetch isolation and failed batches. Seven computed text contrast pairs had
ratios of at least 6.71:1. No TomTom variable, hostname or api_key parameter
found in production assets. Preview, new frontend modules and proxied health
all returned 200.

Chrome and Edge page evaluation timed out. Mobile capture returned an internal
error. No screenshots. Direct tile-host access from Codex returned Windows
error 10013. Real tile appearance, viewport behavior, keyboard interaction,
credit placement and responsive layouts require manual approval per README.
No publication, purchase or deployment.

Elapsed to verification 10 min 26 s. Reserve 22:24–22:36 including documentation,
bringing the previous 128 minutes to 140 minutes. Estimated 13 h 40 min left
assuming no additional unlogged work. Stopped at Phase 6.

### Midnight dashboard refinement | 15 December 2026

Compacted planning fields, risk legend and trip summary. Adjusted viewport-based
map sizing, metric hierarchy, card focus, green recommendation badge and slider.
Removed the canvas shadow and tapered opacity with smoothstep (maximum 148/255).
Forecast weighting, coverage masks, palettes, route fit, attribution, API and
backend logic remain unchanged.

Django check clean. Pytest 197 passed. Frontend 41 passed on first pass, then
42 passed including the second-route selection regression. The other new test
checks edge fading and color preservation. Both production builds passed.
Live Vite health and Dallas to Houston planning returned HTTP 200 (32,000 lb,
25 mi, departure 2026-12-15 19:52 UTC). Three complete routes, 34 checkpoints,
22 forecast locations and 49 hours. Route 1 recommended.
Headless Chrome at 1366x768, 820x1024 and 390x844 timed out on Runtime.evaluate
and returned internal screenshot errors. No browser visual or keyboard pass
claimed. Check at 100% zoom, including all basemaps, attribution, popups,
route selection, keyboard focus and timeline endpoints before approval.

Reserve 5 minutes including verification and logging (approximately 22:50-22:55
PKT), bringing accounted time to 145 minutes, subject to any unlogged work.
No publication or deployment.

## Pre-submission audit | 15 December 2026

The owner manually approved the desktop, tablet-width and 400 px mobile
emulation layouts. Design frozen. No component layout or style changes.
No new automated browser pass is claimed.

| Requirement | Status | Evidence |
| --- | --- | --- |
| Locations, local departure with UTC conversion, cargo lb and 10/25/50 mi | Passed | Planner, trip.js, PlanInput and input/DST tests |
| Geocoding, truck mode and distinct primary plus up to two alternatives | Passed | tomtom.py, test_transport, test_providers and live proxy |
| Endpoints, interval sampling, cumulative progress, proportional ETA fallback | Passed | geometry.py, test_geometry and long-route recovery tests |
| Wind 25/35/45/55, rain .10/.25/.50/>1, snow .5/1/2/>3 | Passed | test_risk checks both neighbors and exact boundaries |
| Strict cargo overrides above 40000 lb at 35 to below 45 mph and above 30000 lb at 45 to below 55 mph | Passed | wind_risk and test_load. At 55 mph every load is blocked |
| Maximum risk, single-count mileage, higher endpoint, weighted average, duration | Passed | summarize and test_recommendation |
| Severe then High miles, mean risk, time and deterministic ID tie | Passed | recommend, explanation and ranking tests |
| Unknown and No Travel exclusions, no eligible route, fewer alternatives | Passed | planning and comparison tests |
| ETA weather, original UTC hour, rain plus showers, snowfall depth and wind conversions | Passed | open_meteo, test_providers and test_planning |
| Three basemaps, map controls, popup ETAs, route cards and safety notice | Passed | source review, layer and markup tests, owner visual approval |
| 49 hourly positions, three layers, bounded interpolation and gaps | Passed | forecast and canvas suites, all 147 layer/hour combinations |
| Error handling, caching, bounded retries, cancellation and validation | Passed | transport, provider, trip and planning suites plus controller review |
| Dependency consistency, tests, migrations and build | Passed | results below |
| Credential hygiene and local Git candidate inventory | Passed | 53 untracked candidates, zero tracked files, commits or Git objects. No secret patterns in candidates or seven generated assets. Both environment example values empty. Internal ignored backups preserved and excluded from submission. Pattern checks cannot prove absence of arbitrary secrets |
| README | Passed | English setup, architecture, risk rules, limitations, attribution, deployment checklist and test commands. Local links resolved |
| Default settings for production | Failed | check --deploy warnings security.W001, W002 and W003. Local settings omit security, clickjacking and CSRF middleware. No public host configuration or production server |
| Hosted provider access and production verification | Pending | Register Stadia domains, verify headers, satellite entitlement, quotas and provider terms. Require stable backend secrets and protect the public endpoint before release |
| Git staging and commit | Pending | git add --dry-run could not create .git/index.lock in the restricted workspace. Read-only ls-files and check-ignore used. No staging or commit requested or performed |

Audit fixes reject nonzero fractional departure digits that Python previously
truncated, validate successful responses before map rendering, and skip null
forecast location rows. Added two backend and three frontend regression cases.
Expanded ignores for alternate environment, cache, coverage, build, log and
database paths. Verified representative paths with git check-ignore. Replaced
outdated phase notes and UI instructions in README. No changes to scoring,
provider requests, visual design or API fields.

Django check and migrate --check passed. Pytest 199 passed in 0.93 s.
Node 45 passed, zero skipped or failed. Production build succeeded.
pip check and offline requirements dry run passed. npm ls --all passed.
Lockfile v3 matched root declarations and all 102 installed package versions,
with 26 optional entries absent. No clean-network reinstall or fresh external
vulnerability database scan was performed.

Both health URLs returned 200. A genuine Dallas to Houston POST through
Vite returned 200 for 32000 lb and 25 mi, departure 2026-12-15 20:06 UTC.
Three complete routes, 11/12/11 checkpoints, 22 forecast locations and
49 time positions. Route 1 won on duration. This exercised the updated
frontend request helper against the already running backend. Its --noreload
process was not restarted. The new validation was exercised in Django tests.

Performance review found no need to change memoized routes, batched weather,
cached requests or canvas scheduling. Remaining limits include sequential
forecast latency, per-process cache scope and browser cancellation not
stopping in-progress server work. No load test or hosted browser test.

Reserve 5 minutes for audit and documentation, approximately 23:04 to 23:09
PKT. Accounted total 150 minutes excluding unlogged manual time. No purchase,
publication or deployment.

## Production preparation | 16 December 2026
Prepared a single-origin Render Blueprint, production settings and WSGI,
Gunicorn, WhiteNoise assets, host and origin checks, HTTPS, secure cookies,
sanitized logging, shared rolling request limits and upstream attempt budgets.
Kept SQLite and the approved dashboard. Added weather attribution only.
No risk, recommendation, map mode or forecast algorithm changes.

Pytest 212 passed (199 previous plus 13 security/configuration cases).
Frontend 45 passed. Vite built successfully. Local Django check clean.
Production check exited 0 with W005 and W021. HSTS applies to this host only
for one hour pending domain review. No warning suppression.
PyPI failed with Windows socket error 10013. WhiteNoise was unavailable,
so the full smoke check stopped at import. A separate in-process WSGI run
omitted only WhiteNoise and returned 200 for the dashboard and health, 400
for invalid same-origin JSON fields and 404 for a missing API path. All six
asset references existed on disk. No live provider data requested or replaced.
Full static serving, clean Linux install, Gunicorn, Render proxy headers,
hosted attribution and service rights including Satellite remain pending.
Local counters reset on restart and are shared across demo visitors.
No purchase, commit, push, deployment or publication.

Reserve 7 minutes (11:57-12:04 PKT) for implementation and verification.
Prior recorded 150 minutes plus 7 gives 157 minutes. The separate morning
readiness review and any unlogged manual time still need to be deducted.

## WhiteNoise verification | 16 December 2026

WhiteNoise 6.12.0 was installed in the project environment by the owner.
This resolves the earlier local static-serving blocker. Pip check was clean.
Pytest passed 212 tests, Node passed 45 and the Vite production build passed.
The complete backend/smoke_production.py check passed without middleware changes.
An additional direct WSGI run used production settings, temporary offline
credentials and simulated proxy headers. The index and six assets matched
the build byte for byte with correct MIME types. Health returned 200 JSON.
Wrong methods returned 405, invalid planning input 400, foreign origin 403,
unknown API and asset paths 404, HTTP 301 and an invalid host 400.
HSTS, frame protection and referrer headers were present on successful responses.
Deployment warnings W005 and W021 remain. No live provider calls, hosted TLS,
Linux Gunicorn or licence verification. No original PDF was available in the
workspace for an independent comparison. Scope followed the session requirements.
Reserve two minutes for this check and documentation (12:05-12:07 PKT).
Accounted total 159 minutes, excluding the separate readiness review and
unlogged manual work. No commit, push, deployment or purchase.

## Railway preparation | 16 December 2026
Added a root multi-stage Dockerfile and allowlisted build context. Kept Render
as an alternative. The production redirect exception is scoped to the exact
health path when the Railway probe hostname is configured. No UI, provider,
risk or recommendation changes. Added dynamic port and proxy/probe tests.
214 backend and 45 frontend tests passed. Vite build and real WhiteNoise WSGI
smoke passed with six assets and offline configuration. Deployment checks
reported W005 and W021. Docker and Podman were unavailable, so Linux image
build, Gunicorn startup, actual Railway headers, hosted trips and provider
permissions remain unverified. No original PDF was present for independent
comparison. No deployment, purchase, commit or push.
Reserve two minutes (12:44-12:46 PKT). Accounted total 161 minutes excluding
the separate morning review and unlogged manual work.

## Final assessment QA | 16 December 2026

Baseline fcdf12f on main, 64 tracked files, three commits, local origin/main
ahead/behind 0/0. No fetch. Private GitHub reviewer permission and the 5-10
minute Loom remain pending. No PDF found in the project. Independent PDF
comparison was unavailable. Audit used the supplied session requirements.

Only test_planning.py and documentation changed. The existing same_location
guard had no direct API regression. Two synthetic test cases verify 422 before
truck routing for identical input and different labels resolving to one point.
No runtime defect demonstrated or product code changed.

| Local command or probe | Result |
| --- | --- |
| python -m pip check | Exit 0, no broken requirements |
| npm.cmd --prefix frontend run build | Exit 0, Vite 311 ms |
| python -m pytest -q --tb=short, run 1 | Exit 0, 216 passed, 1.06 s |
| npm.cmd --prefix frontend test, run 1 | Exit 0, 45 passed, 899.904 ms |
| python -m pytest -q --tb=short, run 2 | Exit 0, 216 passed, 0.95 s |
| npm.cmd --prefix frontend test, run 2 | Exit 0, 45 passed, 836.5315 ms |
| python backend/manage.py check | Exit 0, zero issues |
| python backend/manage.py check --deploy | Exit 0, W005 and W021. Host-only HSTS, no subdomain commitment or preload without domain review |
| python backend/smoke_production.py | Exit 0, genuine WhiteNoise, dashboard, six asset references, health 200, invalid request 400 and missing path 404. Offline secrets, production settings and Railway host list |
| Docker and Podman command discovery | Neither available. No local Linux container build or startup |
| Isolated headless Chrome, local build | Browser exit 2147483651 at 320 px without measurements. Aborted width sweep before 400, 768, 1024 and 1440. No screenshots or keyboard pass claimed |

Source and suite review covered input, swap handler, DST and UTC, cargo, truck
queries and alternatives, geometry, progress and ETA, hourly unit conversions,
risk thresholds and load boundaries, unknown and blocked coverage, weighted
miles, deterministic ranking, transport failures, quotas and logging.
Reviewed selection, markers, popup fields, cards, keyboard labels, responsive
rules, layer credits, canvas scheduling and prefetched frames. Fit increments
only reset. View recalculates the viewport from memoized bounds. Active route,
checkpoint visibility and mounted forecast state remain intact. No planning
or weather fetch in this path. Tiles may reload. No browser network trace.
Reviewed production secrets, hosts, proxy, origin guards, headers, PORT,
Docker allowlist and Render alternative. Render was not launched.

### Owner's manual browser verification | 16 December 2026

The owner visually inspected the layout at 320 px, 400 px, 768 px, 1024 px
and desktop widths, verified Tab navigation and visible keyboard focus,
and confirmed that the existing Fit Routes control restored the planned
routes to view after panning away. These manual checks are separate from
the two 261-test runs. The headless browser limitations above still apply.

Owner evidence (not repeated by local automation) at
https://waycast-production.up.railway.app and /api/health/ includes online
Railway service after clearing the custom start command, dashboard and health
JSON, three routes each for Dallas-Houston (33/33) and Denver-Grand Junction
(45/45), route metrics and recommendation, Moderate arrival popup, selection,
Terrain/Satellite/Dark, Wind/Rain/Snow and timeline. Stadia domain authentication and authorized Professional
trial resolved the imagery notice. Trial expires 30 December 2026. Satellite
may lapse. Railway trial resources, quotas, licensing, availability and
weather vary. No fresh live requests, commit, push, purchase or deployment.

Reserve 13:42-13:45 PKT, three minutes. Recorded 161 + 3 = 164 minutes.
796 minutes remain before deducting the separate readiness review and any
unlogged manual setup, hosted QA and recording time.
Credential pattern scan returned zero matches across 64 tracked files and seven build assets. This cannot prove absence of arbitrary secrets. Both git diff --check and git diff --cached --check exited 0. Git noted Windows line-ending conversion only.
