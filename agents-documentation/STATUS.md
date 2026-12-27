# Status: resume here

Last handoff: 2026-12-26

## 2026-12-26: threat model agreed, trademark lines done

- [THREAT-MODEL.md](THREAT-MODEL.md) is agreed (D9): tier Published,
  inherits from none, five rows of accepted and deferred risks.
- Lawra's trademark review is applied to the README: the owner lines, the
  non-affiliation sentence in the opening paragraph, the registered sign
  after "Meshtastic" (twice), no possessive, and the Copilot credit without
  "SDK". Not yet read by Commela. **Left for the release:** replace "Later
  work was developed with" by "The changes in version X and later were
  developed with". Next step 2 below (trademark lines) is therefore done.
- **Next, before the bench check:** the pre-release security review
  (round one, full). It starts at `833fe17`, because the fixes of
  2026-12-25 were never verified, and includes I-6 (`README.md:199`
  against SECURITY.md).

The **standardize plan is done** (Parts A to F, 2026-12-25), and the
product is **renamed to OZO Mesh Weather Beacon** (rename plan steps 1 to 3;
GitHub repo `onezeroone-dev/OZO-Mesh-Weather-Beacon`, clone folder
`OZO-Mesh-Weather-Beacon`; system identifiers such as `ozo-meshtastic-tw`
unchanged on purpose, D7). The human answered every open question (D8,
items 1-18), and Snakey and Linny implemented them. Contesta's second
audit: green and sound (KNOWLEDGE.md); her two gaps were closed. Commela's
Part F rewrote the README (accessibility, accuracy, Trademarks,
Acknowledgements) and brought the comments to house style. Nothing is
released; `main` is still v1.0.0.

**Tests (2026-12-25, final code):** Windows 3.14 513 passed, 26 skipped
(Linux-only installer tests); WSL Debian 3.13.5 539 passed as a normal
user; Ruff and mypy clean. Command: `.venv\Scripts\python -m pytest`
(Linux `.venv/bin/python -m pytest`).

## Blocker

None. A release waits on the bench check (next step 1).

## Next steps

1. **Bench check before any release** (Linny, with the human at the bench;
   read `~/Git/Orchestrator/claude/knowledge/electronics-bench.md`): on
   Raspberry Pi OS, install from `development` with `sudo ./install.sh`,
   then `--check` with the real radio on serial under the hardened unit
   (`SystemCallFilter=~@privileged @resources`, `SocketBindDeny`), one
   real broadcast, `systemctl status ozo-meshtastic-tw` (Description now
   "OZO Mesh Weather Beacon broadcaster"). Also confirm on armhf:
   `pip install --upgrade pip` in the venv works, and whether every
   dependency has a wheel (decides `--only-binary`, D8.1). Pass: OK lines
   and a message on the mesh. Any FAIL: journal output to Linny.
2. **Before the release (Lawra):** trademark lines for names the README
   uses but nobody verified: LoRa (Semtech), Waveshare, Seeed, Python,
   GitHub Copilot, VS Code (other OZO READMEs have the GitHub and Microsoft
   lines). Check the Acknowledgements credit wording; at release, "Later
   work was developed with Claude..." becomes "Version X and later were...".
3. **Release** (ask the human): version number by
   `~/Git/Orchestrator/claude/knowledge/releases-and-publishing.md`
   (licence change, rename, new installer behaviour: likely 1.1.0;
   `pyproject.toml` version in step), then `merge-release`. Release notes:
   renamed, GPL-3.0-only, nothing to change on an installed Pi beyond the
   usual re-run of `install.sh`. Then rename plan step 4: update the
   onezeroone.dev post together (Claude drafts, the human publishes).
4. **I-6 (PaulBlart, open):** why `--dry-run` refuses under `sudo -u`; the
   README's Install section still says to run `--dry-run` with plain
   `sudo` (root), against SECURITY.md. Reproduce, then fix the README or
   the code.
5. **Rename step 2.3:** if the OZO Linux Lab Debian 13 VM has a clone, run
   `git remote set-url origin
   git@github.com:onezeroone-dev/OZO-Mesh-Weather-Beacon.git` there (the
   GitHub redirect keeps it working meanwhile).
6. **Backlog (should fix and nit):** `next_run` parses times itself instead
   of calling `_parse_hhmm`; the window branch's `local_now.replace(...)`
   copies `fold` (Commela/Snakey: probably harmless, look with D8.6);
   `uninstall.sh` usage error exits 2 (OZO codes are 0, 1, 3010; Linny);
   onboarding S-3 (type hints), S-6 (pathlib); gpsd connected twice in
   `check_radios.py`; venv after a Python minor upgrade (`--clear`?);
   install-time radio check with the unit's groups (`runuser -g dialout -G
   ozo-meshtastic`); `TooManyRedirects` possibly permanent in
   `_transient`; a CI workflow (propose to the human first).

## Done but unverified

- The hardened unit with a real serial radio, gpsd with a fix, and
  meshtasticd in TCP mode (no hardware; sandbox probes on the lab VM only).
- `pip install --upgrade pip` inside a real Debian 13 or Pi OS venv
  (installer tests stub pip).

## Open questions (for the human)

1. The release: version number and timing, after the bench check (D8.15).
2. Spring-forward gap: a fixed time in the skipped hour (02:30) fires at
   03:30 daylight time (Python's default; the same instant as 02:30
   standard time). The consultant recommends keeping it; the README
   documents it. Say if 03:00 is wanted instead.
