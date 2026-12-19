# Operator console study

Objective: make policy, reliability, and evaluation evidence inspectable without demo metrics. Derive rolling metrics from the newest 500 traces. Show empty states when samples are absent. Validate nearest-rank percentile boundaries, cache denominators, and chronological ordering independently of backend reporting. Verify six routes at phone and desktop widths with Playwright against the running API.

## Validation

Two Vitest cases cover quantiles, denominator choice and chronological ordering. Two Playwright journeys exercise all six pages at 1440 × 960 and 390 × 844, fail on HTTP errors, browser exceptions, console errors or page-level overflow, and save 12 real screenshots when CAPTURE=1. Final run passed both journeys in 14.5 seconds using installed Chrome. Lint and typechecked production build passed.

From frontend after installing backend/.venv and npm ci, run npm run e2e with CHROME_CHANNEL=chrome, REQUIRE_REPORT=1 and CAPTURE=1. Alternatively install Playwright Chromium and omit CHROME_CHANNEL. The test creates an in-memory fixture gateway, submits 76 mixed-policy requests, sends PII and verifies a trace opens, applies routing defaults, displays the saved Ollama replay and MiniLM ablation, and sends a request with an injected 503. Provider timing in the operational screenshots describes the fixture only. The evaluation screen reads the saved report. Wide tables scroll horizontally on mobile.

Initial tests exposed an ambiguous text locator and fault-control labeling. Explicit accessible labels and a save status region fixed the failures. A mobile legend collision required reserving chart space. Windows sandbox restrictions on server teardown required a normal local Playwright run. No benchmark numbers were hardcoded into the console.
