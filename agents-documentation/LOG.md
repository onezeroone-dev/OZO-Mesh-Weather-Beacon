# Session log

Newest first. Use 3–6 lines per session.

## 2026-12-26 (third session: before the bench check)

- Agents: the consultant, Snakey, Linny, Lawra, Commela, Contesta.
- Snakey closed Contesta's G1 to G3 (test-only). Linny fixed the two
  installer bugs and closed a write-access gap Contesta found (D11).
- Lawra allowed three of Commela's four README edits, applied; the fourth
  (the photo frame's "Waveshare's") needs no change.
- Contesta: audit of 53 mutants, then a final run; IDs in her report,
  `claude/reviews/2026-12-26-contesta-ozo-mesh-weather-beacon-f1.md`.

## 2026-12-26 (second session: pre-release security review)

- Agents: the consultant, PaulBlart (two rounds), Snakey, Commela, Contesta.
- PaulBlart, round one from `833fe17`: OK to release after the bench
  check; one Low (F-1, the API key and a backslash URL), I-6 answered,
  seven informational notes. He also found the suite red: a test read the
  real clock against a fixture that ended 2026-12-25.
- Snakey fixed that test and a second one that hung on an earlier date,
  and fixed F-1 (D10); Commela rewrote the README's `--dry-run` passage
  and tidied his comments. Round two: F-1 closed, no new finding.
- Contesta: green and sound (541 + 26 skipped Windows, 567 WSL). 31
  mutants (F01-F17 the fix, C01-C14 the clock tests) plus K01-K02 on the
  test helper: 26 killed; F05, F06, F16 equivalent; C13, C14 survive (gap
  G1, `dry_run`). IDs in her report,
  `claude/reviews/2026-12-26-contesta-ozo-mesh-weather-beacon-f1.md`.

## 2026-12-26 (threat model, trademark lines)

- Agents: the consultant, PaulBlart, Lawra.
- PaulBlart drafted the threat model with the code open; the human agreed
  his seven decisions (D9), and it is now THREAT-MODEL.md. No findings
  round: the pre-release review is still to come.
- Lawra verified the trademark owners (Seeed unconfirmed); the human chose
  the registered sign for Meshtastic, no courtesy email, and confirmed
  version 1.0.0 used the ordinary Copilot extension, not the SDK. Her
  README edits were applied by the consultant; the release sentence waits.

## 2026-12-25 (evening: open questions, rename, Part F)

- Agents: consultant, Snakey (four jobs), Linny (three), Contesta, Commela
- The human answered all open questions with the consultant's
  recommendations (D8 1-15), then three more from the teammates' findings
  (16-18). Snakey and Linny implemented them; Contesta's re-run and delta
  audit (34 mutants, KNOWLEDGE.md) found two gaps, both closed.
- Rename done: GitHub repo, clone folder (a VS Code window held it open
  until the human closed it), Orchestrator files, README, User-Agent
  default, unit Description, `pyproject.toml` name.
- Commela's Part F: README, comments, Trademarks, Acknowledgements.
  Snakey showed open question 6 rested on a wrong analysis (old code
  already fired once). Snakey's WSL slip (tarball into `~`) cleaned up;
  pitfall updated in Orchestrator.

## 2026-12-25 (standardize plan Parts B to E, overnight, independent)

- Agents: consultant, Snakey (three jobs), Linny (two), PaulBlart, Contesta
- The human asked the consultant to work independently overnight on Parts
  B to E, leaving the rename and Part F for the morning.
- B1/B2 by the consultant; B3, B4, C, D and the Python security fixes by
  Snakey; the unit and installers by Linny (lab VM: GID reuse and useradd
  exit 9 reproduced and fixed); PaulBlart's review found no critical or
  high; Contesta audited the final suite.
- Mishap: proving an installer test failed on the old code ran the old
  `uninstall.sh` for real on the lab VM (deleted `/opt/ozo-meshtastic-tw`
  and the unit; Linny restored and purged). Rule now in KNOWLEDGE.md and
  linux-pitfalls.md.
- Left at: STATUS.md next steps (Contesta's gaps, the human's open
  questions, the rename, Part F).

## 2026-12-19 (licence and rename, ninth Orchestrator session)

Agents: the consultant, Lawra.

- Lawra's GPL-2.0 versus 3.0 review; the human chose GPL-3.0-only from the
  next release, with v1.0.0 also offered under it (D6). Wording in the
  standardize plan, Part A.
- Lawra found Meshtastic's trademark policy forbids its name in ours; the
  human chose to rename to OZO Mesh Weather Beacon (D7) and approved the
  rename plan, with the NOAA User-Agent default changed.

## 2026-12-19 (standardize plan)

Agents: the consultant, Snakey.

- Snakey reviewed `check_radios.py` read-only; one must fix (the `dialout`
  hint, line 140), checked by the consultant against pyserial's source.
- The `SystemExit` hypothesis in KNOWLEDGE.md verified (meshtastic 2.7.11).
- The human approved the standardize plan (D2 to D5); licence waits on a
  GPL-2.0 versus 3.0 conversation with Lawra.

## 2026-12-05 (OZO Linux Lab ready)

Agents: the consultant.

- Orchestrator-level side quest, no work on this repo itself: the human declared the OZO Linux Lab ready, and Linny has root on both lab VMs by key. STATUS.md's note on the lab was updated to match (it had said "forthcoming").

## 2026-12-04

- Agents: consultant, Snakey
- Onboarding. Snakey read the Python, shell scripts, systemd unit, tests and README, and ran the existing tests (8 pass).
- Found that the venv in the repo root is gitignored, not committed, and that a small unittest suite already exists.
- Created `agents-documentation/` and the onboarding plan; added the agent documentation pointer to the repo-root `CLAUDE.md`. No project code or docs changed.
- Left at: plan awaiting the human's approval; next is M2, the initial code review.
