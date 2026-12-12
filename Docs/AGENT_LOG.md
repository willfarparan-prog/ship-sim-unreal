# Agent log

Every change made by the agent on branch `phase1/review`, why, and what it
measurably did. Newest last. Machine: MacBook Air (M5, 24 GB, fanless),
UE 5.8.1, Development editor binary run with `-game`, 1600x1000 window at the
game's 70% render scale.

## How things were measured

- **Regression**: `Tools/parity/all.sh`, 18 checks that build SimCore with
  clang and compare it with recorded browser runs (handling, step-size
  stability, traffic, weather, FFT sea, wake, docking, towing, ...).
- **Performance**: `Tools/perf/bench.sh`, the `-ShipShots` picture run
  (the yacht, moderate sea, chase view while measuring) with Unreal's CSV
  profiler. The CSV profiler records the counters `stat unit` shows (frame,
  game thread, render thread, RHI thread, GPU), per-pass GPU times (the
  `stat gpu` list) and the game's own named scopes (`Game/ShipProfile.h`,
  the game-side `stat game` view). Window: 4-11.5 s of the run, about 450
  frames. `TRACE=1` adds an Unreal Insights trace.
- **Noise**: the laptop throttles as it warms. Two identical runs differed by
  0.7 ms of GPU; uncapped runs got 1.5-2x slower on the CPU over four runs. So
  costs are judged from alternating A/B pairs, and at the 60 fps cap the GPU
  slows its own clock when it has slack, so GPU-cost comparisons use
  `UNCAPPED=1` (no frame cap, no vsync).

## Baseline (before any change)

Picture run, capped at 60 fps (as played):

| Thread / pass | mean ms | p95 ms |
|---|---|---|
| Frame | 16.67 | 18.63 |
| Game thread | 2.24 | 3.97 |
| Render thread | 3.62 | 4.17 |
| GPU | 13.60 | 13.80 |
| GPU: shadow depths | 3.75 | 3.81 |
| GPU: base pass | 2.15 | 2.18 |
| GPU: TSR upscale | 2.09 | 2.11 |
| GPU: velocities | 1.20 | 1.23 |
| GPU: Nanite vis buffer | 0.96 | 0.99 |
| GPU: anisotropy pass | 0.54 | 0.55 |
| Game: sim ticks (all boats) | 0.33 | 0.37 |
| Game: place camera (all drawing updates) | 0.47 | 0.57 |
| Game: wakes and bow waves | 0.26 | 0.30 |
| Game: cockpit screens | 0.24 | 1.87 |
| Game: HUD | 0.19 | 0.22 |

The GPU is the limit: 13.6 of the 16.7 ms frame, leaving about 3 ms of
headroom. The game thread is light. Uncapped, the same scene ran at 90 fps
(11.1 ms frame, 11.0 ms GPU) when cool.

All 18 parity checks passed before any change.

## Changes

| # | Commit | Area | Change | Why | Measured effect |
|---|---|---|---|---|---|
| 0 | 794aae6, f48de06, 67ac61d | (pending work) | The superyacht, sea sounds and plants, left uncommitted by earlier sessions, committed to `main` unchanged (the user's choice) | Branch from the game as it is | Built clean |
| 1 | 8da1ce1 | Profiling | `SHIP_SCOPE` named scopes (Insights + CSV) round input, sim ticks, weather, traffic, wake sim, spray, actor and camera placement, ocean, plants, wakes, cockpit, HUD | Needed to see where the game thread goes | ~26 ns a scope (CSV profiler's own benchmark); no behaviour change |
| 2 | a2e50f9 | Test harness | `Tools/perf/bench.sh` + `summary.py`; CSV events marking the measuring window; `-ShipMaxFps=` (test only); `Tools/parity/all.sh` | Repeatable baseline and before/after numbers | - |
| 3 | 54f4ae3 | Docs | `Docs/ARCHITECTURE.md` | Asked for | - |
| 4 | 4e7233c | Correctness | Walker: `GetMovementBaseObject()` cast, replacing deprecated `GetMovementBase()` | The build's only warning; removed in the next UE release | Build now has 0 warnings |
| 5 | d9e0405 | Lifetime | Stop the sea and wake worker threads in `AShipGameMode::EndPlay` | They lived until GC freed the game mode, idling on a dead world after PIE or a level change | Clean exit in every bench run |
| 6 | 398a439 | GPU | `r.AnisotropicMaterials=0` (`[SystemSettings]`) | No material uses anisotropy (no glTF source has it; imported materials wire it at 0), yet every boat was drawn again in a separate pass | Uncapped A/B: GPU 11.22 -> 10.83 and 11.38 -> 10.95 ms (-0.4 ms, -3.6%); capped: see below |
| 7 | e699861 | Test harness | `-ShipTrafficSeed=`; bench runs use fixed weather at 3 pm and seed 1; README | Runs differed by random traffic and weather | - |

## Before / after, capped (as played)

Alternating runs, fixed weather and traffic (`Saved/Perf/before1..after2`).
"Before" is HEAD with `-dpcvars=r.AnisotropicMaterials=1`. The other commits
don't change per-frame work.

| Area | Before (pair 1) | After (pair 1) | Before (pair 2, hot) | After (pair 2, hot) | Change made |
|---|---|---|---|---|---|
| GPU, mean ms | 12.84 | 12.49 | 12.62 | 11.42 | anisotropy pass off |
| GPU: anisotropy pass | 0.51 | - | 0.49 | - | removed |
| Frame, mean ms | 16.68 | 16.67 | 16.99 | 16.93 | (60 fps cap) |
| Game thread, mean ms | 2.32 | 2.30 | 3.39 | 4.11 | none (noise / heat) |
| Game's fps line | 60.0 | 60.0 | 58.9 | 59.2 | - |

Pair 1 (cool) is the clean reading: -0.35 ms of GPU at 60 fps, CPU
unchanged. In pair 2 the laptop was hot: CPU-side times rose 1.5-2x, the
render and RHI threads became the limit and the frame rate dipped below 60,
so its GPU figure means little. **Finding:** when the laptop is hot, it is
the CPU threads, not the GPU, that drop it below 60 fps.

Pictures: before vs after differ by a mean of 1.1/255 (chase) and 0.7/255
(helm), less than two runs of the same build (1.8 and 1.4): no visible
change.

An Unreal Insights trace of the same run is in
`Saved/Perf/insights/trace.utrace` (open it with
`Engine/Binaries/Mac/UnrealInsights.app`). The ShipSim scopes show as
`ShipSim_*` on the game thread.

## Measured but not changed

- **Plants' shadows**: with `-ShipPlants=0` shadow depths fell 3.75 -> 2.73 ms
  and the Nanite visibility buffer 0.96 -> 0.43 ms: the scanned trees (1-2
  million triangles, swaying) cost about 1.5 ms of GPU in this view, most of
  it drawing them into the shadow cascades. Fixing it changes the picture
  (shadows or sway at a distance), so it is a proposal.
- **Two shadow cascades instead of the default** (`r.Shadow.CSM.MaxCascades=2`):
  shadow depths 3.59 -> 2.81 ms, with coarser far shadows. Proposal.

## Proposals (not done: they change the picture or the handling, or are large)

| Proposal | Expected gain | Risk / cost | Needs |
|---|---|---|---|
| Plants: scanned trees and bushes stop casting shadows past ~300 m, or stop swaying (WPO) past ~300 m (`WorldPositionOffsetDisableDistance`) | up to ~1-1.5 ms GPU near the coast | Far trees lose shadow or sway; small | Your OK on the look |
| Velocities written in the base pass (`r.VelocityOutputPass=1`) instead of a separate pass that redraws moving and swaying meshes | some of the 1.1-1.2 ms velocity pass | Project-wide shader recompile; must check TSR on the waves | Your OK; a long first load |
| Cockpit and console screens painted on a worker thread (they are SimCore drawing into plain buffers) | removes the game thread's worst spikes: cockpit p95 1.9 ms capped, 3.6-6.5 ms when hot | Medium change; threading | Your OK |
| One shared "upload a Picture to a texture" helper for cockpit, console and map (three copies of the same code) | tidier, no speed change | Low; a refactor-only commit | Your OK |
| Go-fast: `handling.sh` still capsizes her (roll 180) at every step size in its rough-sea run; physics, not numerics | handling realism | Tuning; the Phase 2 hydro work | Part of Phase 2 A |
| Tuning constants in `Vessel.cpp`/`Hydro.cpp`/`ShipSession.cpp` (live range 3 km, yaw gain, slam threshold, deadrise lift...) moved into data | data-driven per vessel | SimCore must stay engine-free for the parity checks, so JSON, not Data Assets (or a Data Asset that writes the JSON) | Your call |

## Phase 2: audit and roadmap (branch `phase2/roadmap`)

| # | Change | Why | Measured effect |
|---|---|---|---|
| 8 | `Docs/ROADMAP_AUDIT.md`: areas A-F, free plugins, milestones M1-M10, "do next", what's needed from you | Phase 2 brief | None (document only). Handling numbers in it are from `Tools/parity/handling.sh` on this branch, 12 Dec 2026: all stable; go-fast still capsizes in the rough run |

## After Phase 2: limited tree shadows and sway (branch `perf/plant-detail`)

You approved the plants proposal on 12 Dec 2026: keep tree shadows and sway
near the camera for now, and turn them up later on a faster computer.

| # | Change | Why | Measured effect |
|---|---|---|---|
| 9 | Plants cast shadows only from 125 m squares within the detail distance (default 300 m) and stop swaying past it; `-ShipPlantDetail=<m>` | Trees drawn into every shadow cascade were the biggest single shadow cost | Shadow depths 5.21 / 5.24 / 5.21 ms -> 4.37 / 4.73 / 4.61 ms (three alternating pairs: two uncapped, one capped), about -0.65 ms; the Plants scope on the game thread 0.014 -> 0.05 ms |
| 10 | Graphics page row "Tree shadows and sway": near 300 m (low and medium presets), far 1.5 km (high), all (ultra) | So a faster machine can turn them back up | No change in itself; the page's last note shortened to fit |

How it was found. A first version switched shadows per 500 m tile and saved
nothing. Two things together explained it. The sun's shadows only reach
about 510 m (600 m on the level's sun x 0.85 at medium shadow quality). And
a tile with any part within 300 m spans out to about 1 km. So nearly every
tree inside the shadow range still cast one. Limits measured with
`-ShipPlantDetail=1` (only the squares round the camera) and `-ShipPlants=0`:

| Shadow depths (ms) | Run 1 | Run 2 |
|---|---|---|
| Shadows everywhere | 5.41 | 5.09 |
| Only right round the camera | 4.25 | 4.19 |
| No plants at all | 4.16 | 4.18 |

So the trees' shadows cost about 1 ms here, and the 300 m limit wins back
about two thirds of it.

Sway: no measurable change in this view (Nanite visibility buffer 1.29 ->
1.25-1.33 ms): the trees here are mostly farther than the shadow range
anyway.

Caveat on these runs: the Mac was busy. A crash reporter from another
session's crashed filming run has been using a whole core since 11 Dec,
macOS Software Update was working, and the load average was 12-13. Every run
went at about 30 fps, limited by the render thread. That is why the absolute
times are higher than in Phase 1. The before/after differences come from
runs one after the other.

Pictures: before against after, the mean difference per pixel was 1.3-3.4
(out of 255). Two runs of the same build differ by 2.0-5.4, so the change
is no bigger than the noise. The far shore's tree shadows are a little
lighter.
