# Decisions

Append-only. Newest at the bottom. To change a decision, add a new entry that
supersedes the old one, and note that in the old entry.

## D1: Work on branch development for onboarding (2026-12-04)

- **Decision:** Onboarding work (agent documentation, review findings and any
  later fixes) happens on the `development` branch, decided by the human.
- **Alternatives:** Working directly on `main`; a separate feature branch per
  milestone.
- **Why:** Keeps `main` matching the released version 1.0.0 while the project
  is reviewed, and fits the human's habit of squash-merging into `main`.
- **Revisit if:** The human wants per-milestone branches, or the onboarding
  work is merged and finished.

## D2: Standardize before development; supersede the onboarding plan (2026-12-19)

- **Decision (the human):** the standardize plan brings the repo to the full
  standards-tracker row (house files, tests, Contesta, docs, licence,
  security, credits) before development continues. Must fixes found are
  fixed in it; should fixes and nits go to the backlog. It supersedes the
  onboarding plan, which was never approved and is kept for its findings.
- **Alternatives:** house files only (quicker, reviews later); fix every
  should fix too (much longer).
- **Revisit if:** the plan stalls on the licence; its other parts don't
  depend on it.

## D3: Support Python 3.13 and up (2026-12-19)

- **Decision (the human):** the Pi runs Raspberry Pi OS on Debian Trixie,
  Python 3.13. `requires-python = ">=3.13"`; development uses 3.14.
- **Revisit if:** a deployed Pi runs an older Python.

## D4: Development venv in `.venv/`, not the repo root (2026-12-19)

- **Decision (the human):** move the ignored venv (`Lib/`, `Scripts/`,
  `Include/`, `pyvenv.cfg`) to `.venv/`. Onboarding S-1.
- **Why:** tools walk into third-party code in the repo root.
- **Revisit if:** never; it's a local workflow change only.

## D5: Deployed dependencies stay unpinned (2026-12-19)

- **Decision (the human):** onboarding M-2 (a constraints file for
  `install.sh`) is not adopted; installs keep taking the newest versions.
- **Alternatives:** a tested constraints file, so every Pi gets the same
  `meshtastic` version.
- **Revisit if:** an upstream release breaks a deployed Pi, or PaulBlart
  rates the supply-chain risk high (the human decides).
