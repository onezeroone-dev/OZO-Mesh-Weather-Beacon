# Status: resume here

Last handoff: 2026-12-26 (second session: pre-release security review)

The **pre-release security review is closed** (PaulBlart, two rounds,
2026-12-26): no critical, high or medium finding; **OK to release after
the bench check**. Its one Low, F-1 (a backslash in a link or redirect
sent the NOAA API key to another host), is fixed and verified (D10). I-6
is answered and the README corrected: `--dry-run` refuses whenever it
isn't at a terminal, as root too. Two tests that read the real clock were
fixed; one had turned the suite red on 2026-12-26. Nothing is released;
`main` is still v1.0.0. Earlier state: [HISTORY.md](HISTORY.md).

**Tests (2026-12-26, Contesta, green and sound):** Windows 3.14 541
passed, 26 skipped (Linux-only installer tests, ShellCheck); WSL Debian
3.13.5 567 passed as `nobody`; Ruff check and format, mypy clean. Command:
`.venv\Scripts\python -m pytest` (Linux `.venv/bin/python -m pytest`).

Reports, in Orchestrator `claude/reviews/`:
`2026-12-26-paulblart-ozo-mesh-weather-beacon-pre-release.md` (closed),
`2026-12-26-contesta-ozo-mesh-weather-beacon-f1.md` (open: gaps G1 to G6),
`2026-12-26-commela-ozo-electronics-readme-trademark-edits.md` (open: four
questions for Lawra).

## Blocker

None. A release waits on the bench check (next step 1).

## Next steps

1. **Bench check before any release** (Linny, with the human at the bench;
   read `~/Git/Orchestrator/claude/knowledge/electronics-bench.md`): on
   Raspberry Pi OS, install from `development` with `sudo ./install.sh`,
   then `--check` with the real radio on serial under the hardened unit
   (`SystemCallFilter=~@privileged @resources`, `SocketBindDeny`), one
   real broadcast, `systemctl status ozo-meshtastic-tw`. Also:
   - run the README's `--dry-run` line as written (`sudo -u ozo-meshtastic
     ... --dry-run`, typed at the Pi's terminal): PaulBlart verified it
     with `nobody` on WSL only (I-6);
   - keep the installer's full output and `venv/bin/pip config list`: it
     shows whether every dependency has a wheel (decides `--only-binary`,
     D8.1) and whether piwheels.org applies inside the venv (decides
     threat-model wording 2, open question 3);
   - confirm `pip install --upgrade pip` works in the venv on armhf.
   Pass: OK lines and a message on the mesh. Any FAIL: journal output to
   Linny.
2. **Lawra, a short answer** (suggest to the human first) on Commela's four
   questions, all in Lawra's own wording: `README.md:415` ("its" should be
   "that version's"), `:273` (link text to take in "Meshtastic"), `:3`
   (sentence order), and the photo frame's "Waveshare's". Then Commela
   applies what Lawra allows.
3. **Snakey: Contesta's gap G1** (should): `dry_run`
   (`ozo_meshtastic_tw.py:1651-1652`) computes the next broadcast from the
   clock and nothing asserts it; her report gives the test. With it, her
   low items G2 (a socket guard in `connection_target`) and G3.
4. **Linny, two installer bugs** (PaulBlart, not findings): under umask
   027 the venv is `root:root 750`, so the installer stops with a
   misleading "Radio check failed"; `install -d` at `install.sh:48` resets
   a tightened folder mode to 0755 (N-5).
5. **Release** (ask the human): version number by
   `~/Git/Orchestrator/claude/knowledge/releases-and-publishing.md`
   (licence change, rename, new installer behaviour: likely 1.1.0;
   `pyproject.toml` version in step), then `merge-release`. At the
   release: Lawra's edit B ("Later work was developed with" becomes "The
   changes in version X and later were developed with"). Release notes:
   renamed, GPL-3.0-only, the API key fix, nothing to change on an
   installed Pi beyond the usual re-run of `install.sh`. Then rename plan
   step 4: update the onezeroone.dev post together.
6. **Rename step 2.3:** if the OZO Linux Lab Debian 13 VM has a clone, set
   its remote to `git@github.com:onezeroone-dev/OZO-Mesh-Weather-Beacon.git`.
7. **Backlog (should fix and nit):** N-1 (a lone surrogate in the weather
   answer fails the whole cycle; one more range in `CONTROL_OTHER`, ask
   the human); `next_run` parses times itself instead of calling
   `_parse_hhmm`; the window branch's `local_now.replace(...)` copies
   `fold`; `uninstall.sh` usage error exits 2 (OZO codes are 0, 1, 3010);
   onboarding S-3, S-6; gpsd connected twice in `check_radios.py`; venv
   after a Python minor upgrade; install-time radio check with the unit's
   groups; `TooManyRedirects` possibly permanent in `_transient`; a CI
   workflow (propose to the human first); gitleaks over the history (not
   installed; a pattern sweep of 317 commits and GitHub secret scanning
   found nothing).

## Done but unverified

- The hardened unit with a real serial radio, gpsd with a fix, and
  meshtasticd in TCP mode (no hardware; sandbox probes on the lab VM only).
- `pip install --upgrade pip` inside a real Debian 13 or Pi OS venv.
- The README's `--dry-run` line with the real `ozo-meshtastic` account.

## Open questions (for the human)

1. The release: version number and timing, after the bench check (D8.15).
2. **Threat-model wording 1** (PaulBlart; the consultant recommends yes):
   in accepted-risks row 2, "`--only-binary=:all:` would stop it" becomes
   "would stop that build step and nothing else: an installed package's
   own code still runs as root when the installer next starts the virtual
   environment's Python (row 1)".
3. **Threat-model wording 2** (hold until the bench check): the first
   in-scope line gains "(or on piwheels.org, which 32-bit Raspberry Pi OS
   adds as a second package source)" after "on PyPI"; SECURITY.md's "from
   PyPI" follows it.
4. The "Copilot cloud agent" entry under this repo's Actions is listed as
   active (PaulBlart, 2026-12-26). The organization's Copilot Repository
   access is now "none"; the entry stays listed all the same.
5. Spring-forward gap: a fixed time in the skipped hour (02:30) fires at
   03:30 daylight time. The consultant recommends keeping it; the README
   documents it. Say if 03:00 is wanted instead.
