# PeakLoop — test report

Run: `python -m pytest tests/ -q` — **44 passed, 0 failed** (1 Jan 2027).

## Suites

| Suite | Tests | What is covered |
|---|---|---|
| `test_load.py` | 18 | TSS/IF/NP/CTL/ATL/TSB vs hand-computed Coggan values (1h at FTP = 100 TSS; NP of constant power; EWMA convergence; PMC TSB = CTL − ATL; rest-week form recovery; best efforts; interval/climb detection; modeled power incl. FRC = 21.0 kJ on the fixture) |
| `test_parsers.py` | 6 | GPX sample (600 points, duration/distance/power/HR), TCX sample (60 points, laps, 1500 m), FIT sample (120 records, avg power/HR), bad FIT header rejected, dispatch + unsupported type, empty GPX |
| `test_workouts.py` | 8 | Builder duration with repeats, validation errors, planned TSS bands (threshold workout 70–115, easy hour ~39), .ZWO export content, ATP ends on race date, 6 free plans with weekly TSS |
| `test_api.py` | 12 | Health endpoint, all 13 pages HTTP 200, /api/pmc (70 days, CTL > 20 on seeded data), add + complete workout, builder save, GPX/TCX/FIT import via HTTP, plan apply, CSV/JSON export, AI BYOK honest error (400), StackUp partial, .ZWO download |

## Live smoke test (1 Jan 2027)

Started via `./run.sh` (fresh DB + demo seed). All 15 routes returned HTTP 200
(`/health`, `/`, `/calendar`, `/builder`, `/library`, `/plans`, `/atp`,
`/analysis`, `/import`, `/health-metrics`, `/coach`, `/indoor`, `/settings`,
`/compare`, `/api/pmc`, `/api/stackup`). Seeded PMC: CTL 71.5, ATL 87.0,
TSB −15.5 (max CTL 74.6 over 70 days) — the chart is meaningful on demo data.

## Fixes made during testing

- FIT sample file: header was 12 bytes but declared 14 (missing 2-byte header
  CRC) — regenerated with a correct 14-byte header; parser then read all 120 records.
- NP test expectation corrected: with the 30 s rolling window the step-change
  fixture gives NP ≈ 190.9 W, not > 200 — the test now asserts the correct band.

## Not covered by automated tests

- Real Garmin watch file, real vendor OAuth sync, real smart trainer, real LLM
  key — listed in README as "not yet tested — you can test it yourself".
