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

## D6: GPL-3.0-only from the next release; v1.0.0 also offered under it (2026-12-19)

- **Decision (the human, on Lawra's recommendation):** the next release is
  licensed GPL-3.0-only, following the new house default
  (`claude/knowledge/copyright-and-licensing.md`). `LICENSE` becomes the
  unmodified https://www.gnu.org/licenses/gpl-3.0.txt; the README License
  section and each `.py` file get Lawra's wording (standardize plan, Part A).
  The README also says the copyright holder makes v1.0.0 available under
  GPL-3.0-only, so either licence may be used for it.
- **Why:** `meshtastic` is GPL-3.0-only and `requests`, `tzdata` and
  `packaging` are Apache-2.0 (or dual); in the FSF's view none combines with
  GPL-2.0-only. Every dependency fits GPL-3.0 (Lawra read the venv metadata,
  2026-12-19). v1.0.0's exposure was low and contested (no court has said
  whether a Python import makes a combined work); the extra offer for
  v1.0.0 ends the doubt.
- **Alternatives:** stay GPL-2.0-only with an exception; GPL-3.0-or-later.
- **Revisit if:** never for v1.0.0 and later (past releases keep their
  licence); a dependency changes to a licence GPL-3.0 can't take.

## D7: Rename to OZO Mesh Weather Beacon (2026-12-19)

- **Decision (the human):** rename the product and repo so the name no
  longer contains "Meshtastic". The new name is **OZO Mesh Weather Beacon**
  (chosen the same day; repo `OZO-Mesh-Weather-Beacon`). The README says
  it works with Meshtastic.
- **Why:** Meshtastic's trademark policy (checked by Lawra, 2026-12-19)
  forbids its marks "in either the primary or secondary branding of any
  third party product or service names", and its example ("BigCo Project
  Thing") has this name's shape. The project is young (one onezeroone.dev
  post, probably one deployment, in Denver), so a rename costs little now.
- **Backwards compatibility:** system identifiers (`ozo-meshtastic-tw`,
  install paths, service and user names, config keys) are the public
  interface and stay unchanged unless the human decides otherwise (even
  where they still say "meshtastic"); GitHub
  redirects the old repo URL. The rename also touches `projects.txt`, the
  clone folder, the global project files, the standards tracker and the
  onezeroone.dev post.
- **Alternatives:** ask Meshtastic for permission (one email, refusal
  possible); keep the name and accept the risk.
- **Revisit if:** Meshtastic grants a licence for the name.
