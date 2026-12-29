# CVA workbench verification results

**Review base commit:** `453145bab6e7ae54b473301c6e4fe28cb24c217e`  
**Branch:** `peaceful-workbench-review` (uncommitted, unpushed)  
**Environment:** Ubuntu sandbox; Python 3.12.3; Node.js v22.13.0; Chromium 156.0.8078.129; local static server on port 8765.  
**Last full automated run:** 60 tests, 60 passed, 1 skipped. No failures or errors. The skip is the repository’s optional `stellar-sdk` XDR test because that package is not installed.

## Automated checks

| Check | Expected | Actual | Result |
|---|---|---|---|
| Existing core, CVA hardening, and HXL/ISO adapter suite | All required tests pass; optional SDK test may skip | 44 baseline tests passed; optional XDR test skipped | PASS / documented skip |
| Workbench page and parity suite | Security-boundary markup and 10 calculation/parity tests pass | 6 page checks + 10 parity checks pass | PASS |
| Combined `python3 -m unittest discover -v` after adding `tests/__init__.py` | Discover baseline plus all new tests | 60 passed; 1 optional SDK test skipped | PASS |
| Shared fixture parity | Browser and Python row decisions/reasons agree | All 3 shared fixtures match | PASS |
| Boundary and validation checks | Below/equal/above limits; malformed, zero, negative, excess precision, oversized values and unsafe IDs fail or pass as specified | Covered by automated tests; passed | PASS |
| Network/storage static checks | Same-origin runtime assets; no fetch, XHR, WebSocket, persistent storage, telemetry or console logging in app/engine | Page tests passed | PASS |

Reproduce from the repository root with `python3 -m unittest discover -v`. The parity tests also invoke Node.js from Python; no runtime dependency is installed for visitors.

## Browser interaction checks (Chromium)

| Check | Expected | Actual | Result |
|---|---|---|---|
| Valid payout scenario | Local `ALLOW_UNSIGNED` | `ALLOW_UNSIGNED`; current row allowed | PASS |
| Normalized duplicate scenario | Both colliding rows block with `DUPLICATE_BATCH_ID` | Both rows blocked with that reason | PASS |
| Split payment scenario | Earlier CAD 400 row passes; current CAD 400 row blocks over CAD 750 vendor cap | Prior row `ALLOW`; current row `BLOCK / ERR_VENDOR_VELOCITY_CAP_EXCEEDED` | PASS |
| Edit after a result | Result becomes stale and export disables | Stale status shown; JSON export disabled | PASS |
| Invalid precision in browser | Error is shown; prior result remains stale | `12.345` rejected; alert shown and stale set | PASS |
| Reset | Reset current scenario inputs and clear result | Inputs reset to selected scenario; status `Not run` | PASS |
| Explicit JSON export | Valid local JSON with current findings and limits | Parsed Blob JSON; split result contained 2 rows and synthetic disclaimer | PASS |
| Keyboard scenario navigation | ArrowRight moves focus and selection | Focus and selected tab moved to normalized duplicate scenario | PASS |
| Mobile layout at 390 CSS px | No horizontal overflow | Document width 390; scroll width 390 | PASS |
| Runtime exceptions | No uncaught JavaScript exception during tested interactions | None observed | PASS |

## Network and offline observations

A local-server page load requested the workbench HTML, `engine.js`, `app.js`, and the browser’s same-origin `/favicon.ico` request. No third-party host, remote font, image, script, analytics, or API request was observed. Automated source checks found no network API or persistent browser-storage API in the workbench engine/app. Interaction, reset, and JSON export caused no payment or provider request; the download is a locally created Blob.

The page works after it has loaded when network connectivity is disabled. A cold first load with cache cleared and the browser offline fails (`ERR_INTERNET_DISCONNECTED`): there is no service worker or offline application cache. Therefore this is **not an offline-first web app**. The local static files can be served without internet using Python’s local HTTP server; external links require connectivity.

## Responsive, accessibility, links, and manual-review limits

Automated checks verify labels, range names, tab semantics, status/live-region attributes, alert role, reduced-motion styling, same-origin scripts, and local navigation targets. Chromium interaction verified the tab arrow-key path and mobile overflow at one viewport. A full screen-reader, keyboard-only, browser-matrix, color-contrast audit, or WCAG conformance certification was not performed. The screenshots in this package are synthetic examples, not proof of production hosting.

Internal workbench routes and the homepage-to-workbench CTA resolve in the local preview. The local preview served `/` and `/workbench/` with HTTP 200. External GitHub Pages, repository, and email links were not exhaustively validated against live third-party responses during this test run.

## Release and security limits

This was a local review branch. No repository commit, push, Pages deployment, production edit, or repository setting change occurred. No secrets or customer data were used. A separate historical scan covered four locally available commits and tracked Git blobs for common private-key and token shapes and found no matches. That pattern scan is not a complete secret audit. The tracked pre-existing broad ZIP contains internal architecture, threat model, positioning, integration, benchmark, discovery, and commercial files; it is intentionally excluded from the curated public review ZIP and is documented privately for founder review. Public exposure from prior commits cannot be undone by this work.
