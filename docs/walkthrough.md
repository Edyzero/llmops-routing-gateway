# Five-minute operator walkthrough

## 1. Send a realistic request

Start the [local demo](../README.md) with chaos enabled. Choose static_fast in Playground. Try the PII example. Inspect the sanitized text and trace link. Blocking PII rejects it entirely. The fixture is deterministic, so the operator can repeat the same path without credentials or model downloads.

![Playground](screenshots/playground.png)

## 2. Explain an avoided call

Send “What is 15% of 200?” twice with caching on. Open the second trace and compare it with the first. Look for an exact hit and the absence of upstream.invoke. Change 200 to 2000 and check that a fresh invocation appears. Routing shows live entries, hits, time to expiry and budget.

![Routing](screenshots/routing.png)

## 3. Diagnose an outage

Select fast and 503 in the lab. Send repeated uncached fast requests. Compare the requested policy with the delivered model. Check for OPEN, disable the fault and wait ten seconds. Send another request to complete the recovery probe. Confirm CLOSED. Leave each fault set to none.

![Chaos](screenshots/chaos.png)

## 4. Decide what to deploy

Open Evaluation. Compare the heuristic with the learned policy against both static controls. The most accurate configuration has a high p95 and fails the original cost goal. A latency-sensitive team should trial the heuristic on representative traffic before selecting a default. Show the [independent scoring sensitivity](../research/replication/README.md) alongside the chart.

## 5. Reproduce a failure

Find code-108 in the specialist capture. Two fenced blocks propose different SQL semantics. Returning only one unambiguous block is an actionable prompt improvement to test on fresh tasks. For math-102 the follow-up produced a schema-valid 2048 instead of 21012. A shape check cannot fix the arithmetic.

[Mobile overview](screenshots/overview-mobile.png) · [Mobile traces](screenshots/traces-mobile.png) · [Mobile evaluation](screenshots/evaluation-mobile.png)
