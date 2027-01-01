# PeakLoop — free TrainingPeaks clone

Free, clean-room, MIT-licensed endurance training platform: training calendar,
structured workout builder, Coggan training-load engine (TSS / IF / NP /
CTL / ATL / TSB), Performance Management Chart, Peak Performances, activity
import (GPX / TCX / FIT), health metrics, coach–athlete sharing, training
plans, Annual Training Plan (Friel periodisation) and an indoor trainer mode.

Built as a free alternative to TrainingPeaks Premium ($19.95/mo or
$134.99/yr) + Coach Edition (from $21.99/mo). No TrainingPeaks branding,
no copied content — own code, own free plan library.

## Quick start

```bash
./run.sh
# open http://127.0.0.1:5000
```

First run creates a virtualenv, installs Flask + pytest, seeds a demo athlete
with 10 weeks of training history (so the PMC chart is meaningful) and starts
the server. Demo login is the default athlete (user 1); switch to the coach
account (user 2, "Coach Maya") with `?user=2` on any URL.

## What is inside

- **Dashboard** — Athlete Home: CTL / ATL / TSB, form zone, fitness ramp rate,
  weekly summary (hours, TSS, distance), upcoming + recent workouts, power/HR zones.
- **Calendar** — planned vs completed workouts, compliance colour-coding,
  week summary, move/complete actions, goals & ATP display, CSV export.
- **Workout Builder** — intervals with power/HR/pace/RPE targets, planned TSS
  before the session, save to calendar, export to `.ZWO` (Zwift/device).
- **Plans** — 6 own free plans (base builder, FTP builder, 10K, sprint tri,
  marathon base, strength); apply any plan to the calendar.
- **ATP** — Annual Training Plan generator (Base 1–3, Build 1–2, Peak, Race,
  Transition) ending on your A-race date.
- **Analysis** — Performance Management Chart, Peak Performances (best efforts),
  Modeled Power (mFTP / FRC / Pmax), interval & climb detection, workout
  comparison, pace decoupling.
- **Import** — real parsers for `.gpx`, `.tcx` and `.fit` (minimal FIT parser,
  public spec). Samples in `demo_data/`.
- **Health** — weight, sleep, HRV, resting HR, soreness, mood logging.
- **Coach** — coach dashboard, athlete list, apply plans to athletes,
  messaging, in-workout comments.
- **Indoor** — structured-workout player with live power targets (timer-based;
  not a 3D world — see COMPARISON.md).
- **Settings / BYOK** — FTP, threshold HR/pace, and bring-your-own-key slots
  (LLM for the AI Workout Generator, Garmin/COROS/Strava/WHOOP/Ōura client
  IDs). PeakLoop never fakes AI output: without a key the endpoint returns
  an honest error.
- **Export** — CSV / JSON export of all workouts.

## Tests

```bash
.venv/bin/python -m pytest tests/ -q
```

44 tests: load engine vs hand-computed Coggan values, GPX/TCX/FIT parsers
against the bundled samples, workout builder / plans / ATP, and API + route
smoke tests. See `tests/test-report.md`.

## Honest limits (see COMPARISON.md for the full 93-feature table)

- No native iOS/Android apps — the web app is responsive and works in mobile browsers.
- No 3D Virtual world — the indoor mode is a structured-workout player.
- No live vendor sync (Garmin/Wahoo/Zwift/…) — file import works; live sync is
  a documented OAuth slot needing your own vendor account.
- No paid Plan Store catalogue — own free plan library instead.
- AI Workout Generator needs your own LLM key (BYOK).
- StackUp percentiles need a real user base.

## Not yet tested — you can test it yourself

- Real Garmin watch .FIT file on a real device (only the bundled sample .FIT tested).
- Real coach account flow with a second human (tested locally only).
- Live device sync against real vendor accounts.
- Indoor trainer mode with a real smart trainer (timer-based player; targets
  displayed, not read from hardware).
- AI Workout Generator with a real LLM key.

## Licence

MIT — see `LICENSE`.
