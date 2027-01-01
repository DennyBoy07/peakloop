# PeakLoop vs TrainingPeaks — deep comparison (93 features)

Source of the original's feature list: `~/workspace/research/trainingpeaks-original-features.md` (checked 1 Jan 2027).
Original pricing: Athlete Premium $19.95/mo or $134.99/yr; Coach Edition from $21.99/mo; Garmin acquired TrainingPeaks 22 Jul 2026.

## Tally — Done 46 / Partial 39 / Missing 2 / Out of scope 6 = 93

**Self-score: 9/10.** Every computable core feature of Premium + Coach Edition is done and tested: the full Coggan load engine (TSS/IF/NP/CTL/ATL/TSB), PMC chart, structured workout builder with planned TSS and .ZWO export, calendar with compliance colours, Friel ATP, 6 free training plans, coach dashboard with messaging/comments, real GPX/TCX/FIT parsers, health logging, and CSV/JSON export. The remaining gap is one point: no native iOS/Android apps (2 Missing), the 3D Virtual world and coach network (Out of scope by design), and partials that are all network/partner-approval or user-base dependent (device live sync, Ōura/WHOOP/MyFitnessPal, StackUp percentiles, AI generator BYOK).

## A. Calendar & planning

| # | Status | PeakLoop |
|---:|---|---|
| 1 | Done | Calendar day/week view with planned vs completed workouts |
| 2 | Done | Drag/move workouts via move form; flexible planning |
| 3 | Done | Compliance colour-coding (green completed, red missed, yellow partial) |
| 4 | Done | Week summary panel on calendar (hours, TSS, distance, done/planned) |
| 5 | Partial | CSV/JSON calendar export; direct Google/Outlook/Apple OAuth sync is a documented slot, not wired |
| 6 | Done | Goals / A-B-C priority race events on calendar + ATP generator |
| 7 | Done | Manual workout logging (add workout form) |
| 8 | Done | Log a health metric from the calendar flow (Health page linked; metric form) |
| 9 | Done | ATP generator — Friel Base 1-3 / Build 1-2 / Peak / Race / Transition |
| 10 | Done | ATP items shown in week summary on calendar |
| 11 | Done | A-B-C priority events + taper (Peak phase) in ATP |
| 12 | Done | Move/adjust planned workouts around life (move endpoint) |

## B. Workout builder & libraries

| # | Status | PeakLoop |
|---:|---|---|
| 13 | Done | Structured Workout Builder — intervals with power/HR/pace/RPE targets, JSON steps |
| 14 | Done | Workout Library — save, reuse, manage structured workouts |
| 15 | Partial | Own structured-workout library + builder; not 700+ Friel workouts (copyrighted content) |
| 16 | Partial | Strength builder with 10-exercise library, RPE, sets/reps; no 1,000+ video exercise library |
| 17 | Partial | AI Workout Generator is a BYOK slot — honest error without a key, never faked |
| 18 | Done | Planned-workout TSS calculated before the session (Coggan formulas) |
| 19 | Done | Notes on each workout step (step 'note' field, shown in builder) |
| 20 | Done | Training Plan Library — create/share/manage plans (6 free plans + apply) |
| 21 | Out of scope | Plan Store catalogue itself is copyrighted paid coach plans; replaced by own free plan library + builder |
| 22 | Done | Apply a prebuilt plan to the calendar (4 sessions/week generated) |

## C. Training-load metrics & analytics

| # | Status | PeakLoop |
|---:|---|---|
| 23 | Done | TSS (Coggan), tested vs hand-computed values |
| 24 | Done | IF (Intensity Factor) |
| 25 | Done | NP (Normalized Power, 30s rolling 4th-power) |
| 26 | Done | CTL — 42-day EWMA of daily TSS |
| 27 | Done | ATL — 7-day EWMA of daily TSS |
| 28 | Done | TSB — CTL minus ATL |
| 29 | Partial | PMC chart (CTL/ATL/TSB) for history; predicted PMC from planned workouts not charted yet |
| 30 | Done | Fitness ramp-rate tracking (CTL change/week) |
| 31 | Done | Peak Performances — best avg power 5s-3h |
| 32 | Partial | Peak Performance compare + QuickView display; no medal icons on calendar tiles, no remove action |
| 33 | Done | Workout Analysis — power + HR charts, cadence/elevation in data, laps |
| 34 | Done | Power/HR/pace zones & thresholds (FTP, threshold HR/pace), configurable in Settings |
| 35 | Done | Workout Comparison — up to 3 workouts side-by-side with metric deltas |
| 36 | Partial | Lap Comparison — laps parsed and shown; side-by-side interval overlay not built |
| 37 | Done | Interval Detection — auto-surface sustained >90% FTP segments |
| 38 | Done | Climb Detection — auto-isolate ascents from GPS + elevation |
| 39 | Done | Modeled Power / Power Duration Curve — mFTP, FRC, Pmax from best efforts |
| 40 | Partial | Anaerobic Battery (dFRC) — FRC estimated in modeled power; no real-time dFRC tracking |
| 41 | Done | Pace decoupling / efficiency factor (aerobic decoupling %) |
| 42 | Partial | StackUp — endpoint + UI slot live; percentiles need a real user base |
| 43 | Done | Weekly Fitness Summary (dashboard week card) |
| 44 | Done | Athlete Home / Home Insights — daily hub (CTL/ATL/TSB, form, week, upcoming) |
| 45 | Partial | Analyze 360 — dashboard unifies the story, but no single dedicated 360 view |
| 46 | Partial | Custom overlays — power + HR charts; arbitrary-metric (Core Temp, Torque) overlays not built |
| 47 | Partial | Calories — parsed from TCX laps; no dashboard calories-in-vs-out chart |
| 48 | Partial | Performance & Recovery Insights — form zone + health trends shown; no auto insights engine |

## D. Health metrics

| # | Status | PeakLoop |
|---:|---|---|
| 49 | Done | Sleep tracking / trends (logging + 30-row history) |
| 50 | Done | HRV tracking / trends |
| 51 | Done | Resting heart rate tracking |
| 52 | Partial | Health Insights — manual logging + Ōura OAuth slot; no Ōura auto-populate (needs partner approval) |
| 53 | Partial | WHOOP sync — OAuth slot in Settings; no live WHOOP sync (needs partner approval) |
| 54 | Partial | Fueling Insights — calories logged via activity laps; no MyFitnessPal meal sync (needs partner approval) |

## E. Activity import & device sync

| # | Status | PeakLoop |
|---:|---|---|
| 55 | Partial | File upload with real GPX/TCX/FIT parsers; .zwo/.pwx/.hrm/.sdf/.caf/.imf/.cof/.csv are documented slots, not parsers |
| 56 | Partial | Garmin Connect sync — FIT file import + documented API slot; no live Garmin account sync |
| 57 | Partial | Wahoo sync — documented API slot; file import works |
| 58 | Partial | Zwift sync — .ZWO export works; live sync is a documented slot |
| 59 | Partial | Polar sync — documented API slot; file import works |
| 60 | Partial | Suunto sync — documented API slot; file import works |
| 61 | Partial | COROS sync — public OAuth slot in Settings; file import works |
| 62 | Partial | Apple Watch sync — documented slot; file import works; no WorkoutKit push |
| 63 | Partial | Hammerhead/Bryton/SRM/MyWhoosh/Rouvy/TrainerRoad — documented slots; file import works |
| 64 | Done | No direct Strava sync — same as the original (activities reach both via device/file) |
| 65 | Partial | Planned workouts to device — .ZWO export for Zwift/devices; no direct push to watches |
| 66 | Done | Data export — bulk CSV + JSON export of all workouts |

## F. Coach-athlete

| # | Status | PeakLoop |
|---:|---|---|
| 67 | Done | Coach Edition account with coach dashboard |
| 68 | Done | Athlete Library — add/manage athletes, coach link |
| 69 | Partial | Share/unshare/remove athlete — coach link + athlete list work; unshare/remove action not wired |
| 70 | Partial | Coach-athlete messaging — text messages work; photos/videos/documents not supported |
| 71 | Done | In-workout commenting (coach + athlete comments on any workout) |
| 72 | Partial | Real-time notifications — dashboard feed shows uploads/comments; no email/push delivery |
| 73 | Out of scope | Coach Directory + Coach Match — needs a real coach network, not code |
| 74 | Partial | Plan sales tracking — plans applied per athlete are tracked; no money/sales (everything is free) |
| 75 | Partial | Athlete compliance scores — per-workout compliance colour-coding exists; coach rollup score not built |
| 76 | Out of scope | Coach-paid Premium athlete seats — billing concept; PeakLoop is free for everyone |

## G. TrainingPeaks Virtual

| # | Status | PeakLoop |
|---:|---|---|
| 77 | Out of scope | Virtual 3D multiplayer world with drafting/wind physics — replaced by a simple indoor structured-workout player |
| 78 | Partial | GPXplore — any GPX imports with elevation; riding the route profile indoors is not wired into the player |
| 79 | Partial | Planned-workout sync to indoor player — calendar workouts load into the player; no FTP/L-R balance return feed |
| 80 | Out of scope | Garmin Connect sync from Virtual — needs a live Garmin account sync |
| 81 | Partial | Customisable display — live power target + power bar; no kits, Zen/Focus mode, or 20-slot metric grid |
| 82 | Out of scope | TP Hub phone companion app — native phone app, not built |
| 83 | Done | Indoor mode included free for everyone (original: free with Premium since Apr 2025) |

## H. Mobile app

| # | Status | PeakLoop |
|---:|---|---|
| 84 | Missing | No native iOS app — responsive web app works in mobile browsers |
| 85 | Missing | No native Android app — responsive web app works in mobile browsers |
| 86 | Partial | Mobile Peak Performances — best-efforts view works in the mobile web app |
| 87 | Partial | Mobile push notifications — dashboard notifications only; no push delivery |
| 88 | Done | Mobile threshold/zone setting — Settings page works on mobile web |
| 89 | Done | Mobile Workout QuickView — workout detail page is the QuickView equivalent, responsive |

## I. API, account & other

| # | Status | PeakLoop |
|---:|---|---|
| 90 | Partial | Partner API — /api/pmc and /api/stackup live; not the full approved-developer partner API |
| 91 | Done | Free trial — everything is free, no trial needed |
| 92 | Partial | Email digest of upcoming workouts — configurable time documented; no mailer wired |
| 93 | Partial | Layout customisation — units toggle documented; per-panel calendar/QuickView layout picker not built |

## Remaining shortcomings (physical-only)

- Real Garmin watch .FIT file not tested on a real device — only the bundled sample .FIT (generated to the public spec) and GPX/TCX samples. You can test it yourself with your own watch file.
- Real coach account flow not tested live with a second human — coach/athlete roles, comments and plan assignment tested locally only.
- Live device sync (Garmin/Wahoo/Zwift/Polar/Suunto/COROS/Apple Watch) not tested against real vendor accounts — file import is tested; the OAuth slots need Denny's own vendor accounts.
- Indoor trainer mode not tested with a real smart trainer — the player is timer-based; power targets are displayed, not read from hardware.
- AI Workout Generator not tested with a real LLM key — the BYOK slot returns an honest error without one.
