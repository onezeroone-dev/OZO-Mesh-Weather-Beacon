# Plan

## Goal

Bring OZO Mesh Weather Beacon (then OZO Meshtastic Time and Weather) up to the team's quality bar without
breaking existing installs: the code is understood and reviewed, its comments
and docs are accurate and readable, the environment and dependencies are
defined and reproducible, and an automated test suite covers the main
behaviour with the radio, GPS and NWS API mocked.

## Milestones

**2026-12-19:** M1 to M4 are now carried out by the approved
[standardize plan](plans/ozo-meshtastic-time-and-weather-standardize-plan-1.md),
which supersedes the onboarding plan cited below. Before its licence and
docs steps: the approved
[rename plan](plans/ozo-mesh-weather-beacon-rename-plan-1.md) (D7).

**2026-12-25:** the standardize plan (Parts A-F) and the rename plan
(steps 1-3) are done; M1 to M4 below are complete through them. Next: M5.

Legend: `[x]` done · `[~]` in progress · `[ ]` pending · `[-]` dropped

- [x] **M1: Understand the project** (done 2026-12-25 via the standardize plan; KNOWLEDGE.md): read the code, scripts, unit file,
  tests and README; record what it does in KNOWLEDGE.md. Initial read done
  2026-12-04 by Snakey; awaiting the human's review of the plan. Plan:
  [plans/ozo-meshtastic-time-and-weather-onboarding-plan-1.md](plans/ozo-meshtastic-time-and-weather-onboarding-plan-1.md)
  (part A).
- [x] **M2: Initial code review** (done 2026-12-25: Parts C and E; PaulBlart no critical/high): Snakey reviews the Python (Ruff, typing,
  dependency management, the in-repo venv, secrets), grouped as must fix,
  should fix and consider. Linny reviews the systemd unit and install scripts;
  PaulBlart the API key and deployment security. Plan part B.
- [x] **M3: Comments and documentation pass with Commela** (done 2026-12-25: Part F): comments match
  the OZO house style and the code; the README is accurate after M2, has a
  test command that works, and has a credits section. Plan part C.
- [x] **M4: Automated test suite** (done 2026-12-25: Part D; Contesta green and sound twice): extend the existing 8-test suite into a
  pytest suite that covers configuration, scheduling, message building, NWS
  handling, GPS parsing and the radio checks, all mocked. Plan part D.
- [x] **Rename to OZO Mesh Weather Beacon** (D7; done 2026-12-25, rename
  plan steps 1-3; step 4 with the next release).
- [ ] **M5: Bench check and release**: real radio under the hardened unit
  on Raspberry Pi OS (Linny), Lawra's last trademark lines, then a release
  (the human picks the version). STATUS.md next steps 1-3.

## Plan variants

| Plan file | Status | Notes |
|---|---|---|
| [plans/ozo-meshtastic-time-and-weather-standardize-plan-1.md](plans/ozo-meshtastic-time-and-weather-standardize-plan-1.md) | Done (2026-12-25) | Supersedes the onboarding plan and absorbs M2 to M4. Licence decided 2026-12-19 (D6); runs after the rename plan. |
| [plans/ozo-mesh-weather-beacon-rename-plan-1.md](plans/ozo-mesh-weather-beacon-rename-plan-1.md) | Done (2026-12-25, steps 1-3; step 4 at the next release) | Rename to OZO Mesh Weather Beacon (D7), with the NOAA User-Agent default changed. Named for the new repo name. |
| `plans/ozo-meshtastic-time-and-weather-onboarding-plan-1.md` | Superseded (2026-12-19), kept for its findings | Written 2026-12-04 by Snakey; never approved |
