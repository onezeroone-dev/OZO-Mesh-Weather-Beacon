# Status: resume here

Last handoff: 2026-12-25 (overnight, consultant working independently)

The **standardize plan**
([plans/ozo-meshtastic-time-and-weather-standardize-plan-1.md](plans/ozo-meshtastic-time-and-weather-standardize-plan-1.md))
is done through **Parts A to E**. Parts F (Commela) and the rename (D7)
were left for the human on purpose. Nothing is released; `main` is still
v1.0.0. The human's decisions are D2 to D7 in [DECISIONS.md](DECISIONS.md).

Done on 2026-12-25 (commits on `development`, 8fb900e to 4640306):
- **B1, B2:** `SECURITY.md` (corrected after PaulBlart: meshtasticd's port
  4403 must be firewalled); GPL-3.0-only `LICENSE` (gnu.org text, SHA-256
  3972dc97...), README License (Lawra's wording incl. the v1.0.0 offer), SPDX
  header in every `.py`. The README **Trademarks** section is still to add
  (Part F; wording in the plan, Part A).
- **B3, B4:** `.venv/` (Python 3.14) from `requirements-dev.txt` (dev tools
  pinned; deployed deps unpinned, D5); `pyproject.toml` (tool settings only).
  The old root venv is still on disk (ignored), waiting for the human.
- **C:** Snakey: M-1 `schedule.times` validation, the numeric-string
  interval crash, the `dialout` hint (errno EACCES), retry guards, Ruff and
  mypy clean. Linny: unit sandbox (`systemd-analyze security` 8.6 -> 2.1),
  root checks, config group repair after uninstall+reinstall (GID reuse,
  verified on the lab VM), reinstall with a surviving group (useradd exit 9).
- **D:** pytest suite with every external mocked (radio, NWS, gpsd, clock),
  plus stubbed installer tests (Linux). Found and fixed a spring-forward
  display bug in `next_run`. **Last runs (Snakey, 4640306): Windows 3.14
  448 passed, 16 skipped; WSL Debian 3.13.5 464 passed.** Contesta's audit:
  see below.
- **E:** PaulBlart: no critical or high. Fixed: M-1 (`pip install
  --upgrade`, so re-running the installer really refreshes deps as the docs
  said), M-2 (SECURITY.md), L-1 (api_key only over https to `api_url`'s
  host, redirects included), L-2 (a malformed NWS field drops only that
  field), L-3, L-4 (`requests>=2.33`), I-1, I-2, I-4, I-7 (warning), I-8,
  I-9. Open: **M-3** (pip as root from PyPI, sdists allowed; the human
  decides), I-6 (why `--dry-run` refuses under `sudo -u`; not reproduced).

**Tests:** `.venv\Scripts\python -m pytest` (Linux: `.venv/bin/python -m
pytest`); setup in README "Development notes" and KNOWLEDGE.md.

## Blocker

None.

## Next steps

1. **Contesta's gaps: closed** the same night (Snakey: M22, M40, M45,
   M58; Linny: S10-S13, all mutants killed; final Windows run 455 passed,
   20 skipped, exit 0). Her re-run on the final tests is still to do
   (optional, quick).
2. **The human's open questions** (below), then:
3. **The rename to OZO Mesh Weather Beacon (D7)**, from the approved
   [rename plan](plans/ozo-mesh-weather-beacon-rename-plan-1.md); left for
   the human because it renames the GitHub repo and the clone folder.
4. **Part F (Commela), after the rename:** README accuracy and
   accessibility, the Trademarks section, credits (Claude (Anthropic) and
   Claude Code; keep the Copilot attribution accurate), comments. Doc notes
   from tonight's teammates:
   - "Upgrading": re-running `install.sh` now upgrades the Python deps.
   - "Uninstall": without `--purge`, the kept config's group becomes `root`;
     `install.sh` restores `ozo-meshtastic`. The installer must run as root.
   - Configuration `noaa.api_key`: sent only over https to the host in
     `noaa.api_url`, never to other hosts or redirects; an http `api_url`
     logs a warning and sends no key.
   - Troubleshooting: `message field <name> omitted: ...` (NWS sent an
     unexpected shape; that field is skipped this cycle); "could not write
     state file" with a custom `state_file` needs `ReadWritePaths=`.
   - Line breaks and tabs in NWS text become spaces; other control
     characters are removed.
   - README line 141 tells operators to run `--dry-run` with plain `sudo`
     (root), against SECURITY.md; depends on I-6.
   - `install.sh` and `uninstall.sh` have no SPDX header yet.
5. **Bench check before any release** (Linny): `--check` with the real
   radio on serial under the new unit (`SystemCallFilter=~@privileged
   @resources`, `SocketBindDeny`), on Raspberry Pi OS. Untested on
   hardware.
6. **Closing:** tracker row, PLAN.md marks the onboarding plan superseded,
   ask the human about a release (a licence change ships in a new version).
7. **Backlog (should fix and nit):** onboarding S-3 (type hints for the
   rest of `ozo_meshtastic_tw.py`), S-6 (pathlib); `getMyNodeInfo()`
   returning None prints OK; gpsd connected twice in `check_radios.py`;
   venv after a Python minor upgrade (`--clear`?); run the install-time
   radio check with the unit's groups (`runuser -g dialout -G
   ozo-meshtastic`); `TooManyRedirects` could be permanent in `_transient`;
   a CI workflow (propose to the human first).

## Open questions (for the human)

1. **M-3 (PaulBlart, Medium):** accept pip-as-root from PyPI as it is
   (D5), or add the lighter steps: `--only-binary=:all:` (no build code as
   root; wheel availability on armhf to test first) and a `pip freeze`
   record in `/opt/ozo-meshtastic-tw`? Also `pip-audit` advice in
   SECURITY.md.
2. **Decided overnight by the consultant, please confirm:** re-running
   `install.sh` now upgrades the Python deps (`--upgrade`), because D5 says
   installs take the newest versions and the README already promised it.
   Downside: a re-run can pull a breaking upstream release.
3. **`ProtectSystem=strict`:** a custom `state_file` outside
   `/var/lib/ozo-meshtastic-tw` is now read-only (warning logged,
   duplicate guard off; fix with a `ReadWritePaths=` drop-in, documented).
   Acceptable, or go back to `full`?
4. **The `OZO_MTW_ROOT` test seam** in the published installers (empty by
   default, warns when set; PaulBlart: not a vulnerability). Acceptable?
5. **`schedule.times` as a JSON object** (keys used as times) worked by
   accident before and is now refused ("must be a list"). OK?
6. **Fall-back repeated hour:** a fixed time such as 01:30 can fire twice if
   the service restarts during the repeated hour. Fire once only?
7. **Summary status:** a field dropped for malformed NWS data still reports
   `status=ok` (logged as a WARNING). Should it be `partial`?
8. **`check_radios`:** a radio whose `getMyNodeInfo()` is None prints "OK
   ... node None". OK, WARN or FAIL?
9. **Mesh text:** also strip C1 controls and bidi overrides (cheap)?
10. **`api_url` proxies:** the key now goes only to `api_url`'s own host,
    so a proxy setup would send NWS's api.weather.gov links keyless. Keep
    the strict rule (recommended) or allow a list of hosts?
11. **I-7:** a world-readable existing config only gets a warning. Also
    `chmod o-r` it?
12. **Dependabot alerts** are off (I-10); on or off?
13. **The old root venv** (`Lib/`, `Scripts/`, `Include/`, `pyvenv.cfg`):
    OK to delete?
14. **`time_zone`:** a bad zone stops the program at startup with a raw
    `ZoneInfoNotFoundError` (under systemd it restarts every 30 s, like any
    startup error). Validate it in `load_config` with a clearer message?
15. Whether to release after Part F and the rename (a version number and
    `merge-release`).

## Done but unverified

- The hardened unit with a real serial radio, gpsd with a fix, and
  meshtasticd in TCP mode (no hardware; sandbox probes on the lab VM only).
