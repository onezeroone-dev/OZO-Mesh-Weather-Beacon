# Status: resume here

Last handoff: 2026-12-05

Onboarding. This is the first time the project has been worked on with agents.
Snakey read the code, scripts, unit file, tests and README, ran the existing
tests (8 pass), and wrote the onboarding plan:
[plans/ozo-meshtastic-time-and-weather-onboarding-plan-1.md](plans/ozo-meshtastic-time-and-weather-onboarding-plan-1.md).
No project code or project docs were changed. Work happens on the
`development` branch ([D1](DECISIONS.md)).

Two corrections to first impressions, both checked on 2026-12-04:

- The virtual environment (`Lib/`, `Scripts/`, `Include/`, `pyvenv.cfg`) is
  **not committed**. It sits in the repo root on disk and `.gitignore` excludes
  it; `git log --all` shows no file under `Lib/` ever tracked. Keeping a venv in
  the repo root is still worth changing (plan, review item S1).
- A small automated test suite **does exist** (`tests/`, unittest style,
  8 tests). It covers radio sending and one config check only, so most of the
  logic is untested (plan, part D).

## Blocker

None.

## Next steps

1. Have the human review and approve the onboarding plan (link above). Ask
   the open questions below at the same time.
2. M2, initial code review (Snakey): follow part B of the plan. Start by
   creating a fresh venv outside the repo, installing `requirements.txt` plus
   `ruff`, `mypy` and `pytest` there, and running `ruff check .`,
   `ruff format --check .` (excluding `Lib/`, `Scripts/`, `Include/`) and
   `mypy ozo_meshtastic_tw.py check_radios.py`. Record the output in the
   review; don't fix code until the human approves the findings.
   **Already found (Snakey, 2026-12-19, read-only review of
   `check_radios.py` only; no tools run):**
   - **Must fix**, line 140 (checked by the consultant): the `dialout` hint
     never shows on Linux. pyserial re-raises the `OSError` as
     `SerialException(errno, ...)` (`serial/serialposix.py:323-325`), a
     subclass of `IOError`, and Python maps errno 13 to `PermissionError`
     only when `OSError` itself is called. Check
     `getattr(exc, "errno", None) == errno.EACCES`, with a test that fails
     on the current code.
   - **Should fix:** lines 177 and 181, `exc or type(exc).__name__` never
     falls back (use `str(exc) or ...`); lines 79-82, `getMyNodeInfo()`
     returning `None` still prints OK; line 114, the hint says "3D-quality
     fix" but `read_gpsd` accepts mode 2; no tests for `gps_hint`,
     `lora_hint`, `run_checks`; no type hints.
   - **Nit:** lines 47-54 connect to gpsd twice; lines over 88 characters.
3. M3, comments and documentation pass with Commela: part C of the plan.
4. M4, test suite: part D of the plan. Tests are a high priority even though
   a suite exists, because coverage is thin.
5. Bring in Lawra on the licence question (KNOWLEDGE.md, "Licence") before the
   next release.

## Done but unverified

- Nothing. No code changed.

## Open questions

- Is the licence GPL-2.0-only or GPL-2.0-or-later? The README says "version 2"
  and doesn't say "or later", and the `meshtastic` dependency is
  GPL-3.0-only. Lawra should look at this.
- Which Python version does the deployed Pi run? The plan assumes Raspberry Pi
  OS on Debian Trixie, which ships Python 3.13 (Inferred, not checked on the
  device). Development uses Python 3.14 on Windows.
- Is a pinned lock or constraints file for the deployed service acceptable?
  Today `install.sh` installs whatever versions are newest on PyPI.
- **OZO Linux Lab (ready 2026-12-05):** two disposable Hyper-V VMs, `OZO Linux Lab AlmaLinux` (AlmaLinux 10, 172.16.1.3) and `OZO Linux Lab Debian` (Debian 13, 172.16.1.4), where Linny has root over SSH (`ssh ozo-lab-alma10`, `ssh ozo-lab-debian13`) to build, lint and test Linux work. Use the WSL distros for quick lint, and the lab when the work needs a real machine. Linny's access to the RPM build hosts is still pending. Details: `~/Git/Orchestrator/claude/labs/ozo-linux-lab.md`.
