# OZO Meshtastic Time and Weather: standardize plan (variant 1)

Status: **Done** 2026-12-25 (Parts A-F; the human's answers to its open questions are D8).

Written 2026-12-19 by the consultant. Approved by the human
2026-12-19. Supersedes the unapproved
[onboarding plan](ozo-meshtastic-time-and-weather-onboarding-plan-1.md),
which stays for reference: its findings (M-1, S-1 to S-6) and its test
table (Part D) are used below.

## Context

The human asked for every OZO repo to meet the house standards, with this
plan done before development continues. "Standardize" means the full row in
`claude/global-projects/standards-tracker.md`: house files and settings,
then tests, Contesta, docs, licence, security and credits (the human,
2026-12-19). Must fixes found along the way are fixed in this plan; should
fixes and nits go to the development backlog in STATUS.md.

**Where the repo stands (2026-12-19):** public, released as v1.0.0
(2026-11-13). Written by the human with Copilot; the team hasn't changed
its code yet. Has `LICENSE` (GPL version 2), `.gitattributes` (LF),
`CLAUDE.md`, `agents-documentation/`, GitHub security settings all on, and
an 8-test unittest suite. Missing: `SECURITY.md`, a copyright line, the
house licence wording, credits, and every review column.

**The human's decisions, 2026-12-19:** the Pi runs Python 3.13 (Debian
Trixie), so the code supports 3.13 and up (development uses 3.14). The
development venv moves from the repo root to `.venv/`. Deployed
dependencies stay unpinned (the onboarding plan's M-2 is not adopted).

**Order inside this plan:** everything except Part B2 can start at once;
B2 waits for Part A.

**Backwards compatibility:** configuration keys, command-line options
(`--config`, `--once`, `--dry-run`, `--check`), install paths, service and
user names, and message formats are the public interface. Every change
keeps them working; anything that can't goes to the human first.

## Part A: GPL-2.0 or GPL-3.0 (Lawra, then the human)

**Done 2026-12-19.** The human chose GPL-3.0-only from the next release,
with v1.0.0 also offered under it (DECISIONS.md D6), and decided to rename
the project to OZO Mesh Weather Beacon (D7). B2 can go ahead. Lawra's wording for B2 (Commela fits it in Part F
and keeps the v1.0.0 sentence and "sections 15 and 16" intact):

```
## License
Copyright (C) 2026 Andy Lievertz.

This program is free software, released under the [GNU General Public License, version 3 only (GPL-3.0-only)](LICENSE). It comes with no warranty, to the extent permitted by law; see sections 15 and 16 of the licence. Weather and alert information is relayed from NOAA/NWS and must not be relied on for safety-critical decisions.

Version 1.0.0 was released under the GNU General Public License, version 2 only (GPL-2.0-only). The copyright holder also makes version 1.0.0 available under GPL-3.0-only, so either licence may be used for it.
```

Header for each `.py` file:

```
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
```

Trademarks (Meshtastic and Raspberry Pi checked against the owners' pages
2026-12-19; Debian and Linux from the house file; NOAA gets non-affiliation
only, its data is public domain). Still unverified: LoRa (Semtech),
Waveshare, Seeed, Python, Copilot and VS Code, which the README also names.

```
## Trademarks
Meshtastic is a registered trademark of Meshtastic LLC. Raspberry Pi is a trademark of Raspberry Pi Ltd. Debian is a registered trademark owned by Software in the Public Interest, Inc. Linux is the registered trademark of Linus Torvalds in the U.S. and other countries. Claude and Claude Code are trademarks of Anthropic. This project isn't affiliated with, sponsored by or endorsed by any of these organisations, or by NOAA or the National Weather Service; their names are used only to identify the software, hardware and data sources the service works with.
```

Lawra's dependency check (venv metadata): `meshtastic` GPL-3.0-only;
`requests`, `tzdata` Apache-2.0; `certifi` MPL-2.0; `urllib3`,
`charset-normalizer`, `bleak`, `PyYAML`, `tabulate` MIT; `idna`,
`protobuf`, `Pypubsub`, `pyserial` BSD; `packaging` Apache-2.0 OR
BSD-2-Clause; `typing_extensions` PSF-2.0. All fit GPL-3.0. On the Pi,
`bleak` pulls `dbus-fast` (believed MIT, unverified).

The original brief follows.

The human intended GPL version 2, and v1.0.0 shipped saying "GNU General
Public License, version 2". But the `meshtastic` library it's built on is
GPL-3.0-only, and `requests` is Apache-2.0; in the FSF's view neither
combines with GPL-2.0-only. GPL-3.0 may be fine (the human, 2026-12-19),
pending Lawra's house review of GPL-2.0 versus GPL-3.0. Then, for this
repo, Lawra covers:

- every dependency's licence (from `requirements.txt` and what it pulls
  in), and whether importing a pip-installed library makes a combined work;
- the human holds the copyright, so later versions can be relicensed;
  v1.0.0 stays under the licence it shipped with;
- trademark lines for the names the README mentions (Meshtastic, Raspberry
  Pi, Debian, Linux, NOAA).

The human decides. Only Part B2 waits for that decision.

## Part B: House files and the venv (consultant, Snakey)

1. `SECURITY.md`, modelled on `OZO-Virt-Install/SECURITY.md`, including a
   "Setting it up safely" section (the API key and config permissions, the
   service user, `dialout`). PaulBlart checks it in Part E.
2. After Part A: `LICENSE` (replaced only if the licence changes) and
   README `## License` with `Copyright (C) 2026 Andy Lievertz.` (first
   commit 2026-11-01) and the decided licence's house wording. A licence
   change ships in a new version; whether and when to release follows
   `knowledge/releases-and-publishing.md` and is the human's call.
3. Venv: add `.venv/` to `.gitignore`; Snakey creates `.venv` with
   `requirements.txt` plus the dev tools; README and KNOWLEDGE.md
   development notes updated. The old root venv (`Lib/`, `Scripts/`,
   `Include/`, `pyvenv.cfg`, ignored, never committed) is removed only after
   the human confirms nothing else uses it.
4. `pyproject.toml` with `requires-python = ">=3.13"` and Ruff, mypy and
   pytest settings only; it doesn't become an installable package
   (onboarding S-2).

## Part C: Code review and must fixes (Snakey, Linny)

Snakey runs Ruff and mypy from `.venv` and confirms the onboarding
findings and today's `check_radios.py` review. Linny reviews the systemd
unit, `install.sh` and `uninstall.sh`. Must fixes are fixed here, each
with a test that fails on the old code:

- M-1: unvalidated `schedule.times` can crash-loop the service.
- `check_radios.py:140`: the `dialout` hint never shows (pyserial raises
  `SerialException`, not `PermissionError`).
- Any new must fix the tools or Linny find.

Should fixes (S-1 is done in Part B; S-2 to S-6, today's should fixes)
go to the backlog.

## Part D: Tests (Snakey), then Contesta's audit

Adopt pytest as the runner (the unittest tests run unchanged) and build
out the onboarding plan's Part D table, every external system mocked:
radio, NWS API, gpsd, time. Run on 3.13 and 3.14: Windows locally, and
WSL or the OZO Linux Lab Debian 13 VM for Linux. Document `python -m
pytest` in the README and KNOWLEDGE.md. A CI workflow is proposed to the
human, not added without asking. Then Contesta runs and audits the suite;
her verdict fills the tracker's Contesta column, and missing tests she
rates must fix are written here.

## Part E: Security review (PaulBlart, with Linny)

The NWS API key (config permissions, never logged), `install.sh` running
pip as root from PyPI (unpinned by the human's choice: PaulBlart may still
rate the risk, and the human decides), systemd hardening, the Pi as a
network device, and `SECURITY.md`. A critical or high finding stays open
until the human decides.

## Part F: Docs and credits (Commela)

Last: comments against the house style, README accuracy (venv, test
command, licence) and accessibility, a credits section naming Claude
(Anthropic) and Claude Code, keeping the existing Copilot attribution
accurate, and the trademark lines from Part A.

## Closing

Update the tracker row; mark the onboarding plan superseded in PLAN.md;
ask the human whether to release (a version number and `merge-release`);
run the `handoff` skill.

## Teammates

Lawra (A), Snakey (B to D), Linny (C, E), Contesta (D), PaulBlart (E),
Commela (F).
