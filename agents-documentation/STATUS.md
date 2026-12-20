# Status: resume here

Last handoff: 2026-12-19

The human approved the **standardize plan**
([plans/ozo-meshtastic-time-and-weather-standardize-plan-1.md](plans/ozo-meshtastic-time-and-weather-standardize-plan-1.md)),
which brings the repo up to every house standard before development
continues. It supersedes the never-approved onboarding plan (kept for its
findings and test table). Still no project code changed. The human's
decisions are D2 to D7 in [DECISIONS.md](DECISIONS.md): the Pi runs Python
3.13, the dev venv moves to `.venv/`, deployed dependencies stay unpinned,
the next release is GPL-3.0-only (v1.0.0 also offered under it), and the
project is to be renamed **OZO Mesh Weather Beacon** (Meshtastic's
trademark policy forbids its name in ours).

On 2026-12-19 Snakey reviewed `check_radios.py` read-only (as a test of
the team's shared instructions). Findings are below under Part C.

## Blocker

None. Part A (licence) was done 2026-12-19.

## Next steps

1. **The rename to OZO Mesh Weather Beacon (D7):** carry out the approved
   [rename plan](plans/ozo-mesh-weather-beacon-rename-plan-1.md)
   (2026-12-19, with the NOAA User-Agent default changed), covering the rename (GitHub repo, `projects.txt`, clone folder, global project
   files, standards tracker, README title, the onezeroone.dev post),
   keeping system identifiers unchanged. Best done before B2 and Part F,
   so the licence and docs edits use the new name. Lawra's licence,
   header and trademark wording is in the plan, Part A.
2. **Parts B to F** can start in parallel with step 1 (see the plan):
   `SECURITY.md`, the `.venv/` move, `pyproject.toml`; Snakey's Ruff and mypy
   review with Linny on the unit and scripts; the pytest suite and
   Contesta's audit; PaulBlart; Commela last.
3. **Part C must fixes, already known**, each with a test that fails on the
   old code:
   - Onboarding M-1: unvalidated `schedule.times` crash-loops the service
     (`load_config`, `ozo_meshtastic_tw.py:91`; raises in `next_run`).
   - `check_radios.py:140` (checked by the consultant): the `dialout` hint
     never shows on Linux. pyserial re-raises the `OSError` as
     `SerialException(errno, ...)` (`serial/serialposix.py:323-325`), a
     subclass of `IOError`, and Python maps errno 13 to `PermissionError`
     only when `OSError` itself is called. Check
     `getattr(exc, "errno", None) == errno.EACCES`.
4. **Backlog (should fix and nit, after the plan):** onboarding S-2 to S-6;
   from the 2026-12-19 review of `check_radios.py`: `exc or
   type(exc).__name__` never falls back (lines 177, 181; use `str(exc) or
   ...`), `getMyNodeInfo()` returning `None` still prints OK (79-82), the
   hint says "3D-quality fix" but mode 2 is accepted (114), no type hints;
   nits: gpsd is connected twice (47-54), lines over 88 characters.

## Done but unverified

- Nothing. No code changed.

## Open questions

- Whether to release after the plan (a version number and `merge-release`);
  a licence change ships in a new version.
- **OZO Linux Lab:** Debian 13 VM (`ssh ozo-lab-debian13`, Python 3.13) for
  Linux test runs; WSL first. Details:
  `~/Git/Orchestrator/claude/labs/ozo-linux-lab.md`.
