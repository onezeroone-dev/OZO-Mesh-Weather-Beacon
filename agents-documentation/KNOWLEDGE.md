# Knowledge

Labels: **Verified** (observed or tested, with evidence) · **Inferred**
(reasoned, not tested) · **Hypothesis** (to be tested)

## Environment and commands

- **Test command** (from the repo root): `.venv\Scripts\python -m pytest`
  (Linux: `.venv/bin/python -m pytest`). Setup: `py -3.14 -m venv .venv`, then
  `.venv\Scripts\python -m pip install -r requirements-dev.txt` (dev tools
  pinned there; deployed deps in `requirements.txt` stay unpinned, D5).
  Lint and types: `ruff check .`, `ruff format --check .`, `mypy` (settings
  in `pyproject.toml`). **Verified** 2026-12-26 (Contesta, with the installer fixes): Windows 3.14 542
  passed, 34 skipped (33 Linux-only installer tests, 1 ShellCheck); WSL
  Debian 3.13.5 576 passed, as a normal user.
  The old `python -m unittest discover -s tests` still runs the
  unittest-style tests only. No Python 3.13 on this Windows machine; use WSL
  Debian or the lab VM for 3.13, on a separate copy (the `/mnt/c` checkout
  gives git "dubious ownership"; never set `safe.directory`).
- **Test layout:** `tests/conftest.py` has the fake NWS (`NwsRouter`, host
  `ozotest-zz-nws.invalid`, fixtures in `tests/fixtures/`); gpsd is a fake
  socket; the radio is a patched `open_interface`. Installer tests run
  `install.sh`/`uninstall.sh` under bash with every system command stubbed
  and `OZO_MTW_ROOT` (a test seam, empty by default) pointing at a temp
  folder; Linux only.
- **Never prove an installer test fails by running the old installer for
  real:** the old scripts have no `OZO_MTW_ROOT` seam, so their `rm -rf`
  hits real paths (it deleted lab files on 2026-12-25). Use a container.
- The old root venv (`Lib/`, `Scripts/`, `Include/`, `pyvenv.cfg`) is still
  on disk, ignored; remove it once the human confirms nothing uses it.
- Sun and moon expectations come from USNO's API; for Denver query
  `tz=-7&dst=true` (`tz=-6&dst=true` shifts every time by an hour).
  **Verified** (Snakey, 2026-12-25).
- Running a live broadcast needs Linux, `gpsd` and a radio; on Windows,
  `ozo_meshtastic_tw.py --config config.json --dry-run` from an interactive
  terminal exercises the message builder, falling back to the system clock.
  **Inferred** from the code and README; not run.

## Architecture and key facts

- Two Python files: `ozo_meshtastic_tw.py` (about 1,400 lines: config
  loading and validation, retry, gpsd reader, NWS client, sun and moon
  calculations, message builder, scheduler, radio sender, service loop and the
  `--once`, `--dry-run` and `--check` modes) and `check_radios.py` (GPS and
  LoRa checks, imported by `--check` and run by `install.sh`). **Verified**
  (read in full).
- Dependencies: `requirements.txt` lists `meshtastic>=2.3`, `requests>=2.31`,
  `tzdata>=2024.1`, lower bounds only. There's no `pyproject.toml`, lock or
  constraints file, and no `requires-python`. **Verified**.
- Deployment: `install.sh` (Debian, run with sudo) installs `python3`,
  `python3-venv` and `gpsd` with apt, creates system user `ozo-meshtastic`,
  copies the two scripts to `/opt/ozo-meshtastic-tw`, builds a venv there,
  installs the config to `/etc/ozo-meshtastic-tw/config.json` (root-owned,
  mode 0640), runs `check_radios.py` as the service user and only then
  installs and enables the unit. The unit runs the venv's own interpreter.
  **Verified** (read in full).
- The NWS `api_key` is optional and empty in `config.example.json`;
  `config.json` is gitignored. No secrets are in tracked files. **Verified**
  (grep for `api_key`, `token`, `password`, 2026-12-04).
- The service keeps `last_sent.json` in systemd's `StateDirectory` to skip a
  broadcast if one was sent within `schedule.min_interval_seconds` (a guard
  against restart loops). **Verified** (read `state_path`, `broadcast_once`).
- Comments and docstrings follow the OZO house style (DESCRIPTION,
  PARAMETERS, RETURNS, RAISES blocks, and a comment before each step).
  **Verified** (read in full).

## Licence

- The project is GPL version 2 (`LICENSE`, README "License"); the README
  doesn't say "or later". The `meshtastic` package declares
  `License: GPL-3.0-only` in its metadata. GPL-2.0-only and GPL-3.0-only are
  generally considered incompatible when combined into one program, so this
  needs Lawra's review. **Verified** (the licence strings); **Inferred** (that
  it's a problem).

## Pitfalls and fixes

- **The API key rule judges a URL twice** (D10, 2026-12-26): `_origin` on
  the text and `_sent_origin` on requests' prepared URL, and both must
  match `api_url`. requests picks the connection host with `urlparse` of
  the prepared URL (`adapters.py`, 2.34.2). The tests in
  `tests/test_nws_api_key.py` check that premise against the installed
  requests through `urllib3.PoolManager.connection_from_host`, so a
  future requests or urllib3 that reads a backslash differently fails
  them loudly. **Verified** (PaulBlart, Contesta). General form:
  `~/Git/Orchestrator/claude/knowledge/python-pitfalls.md`, "URLs".
- **Tests fix the program's clock:** `patch.object(app, "datetime",
  Mock(wraps=datetime))`. A dated fixture read against the real clock
  expired on 2026-12-25 and turned the suite red; a test that patched
  `sleep` and waited for a dated target hung on an earlier date. Contesta
  found no other test that can fail or hang by date (**Verified**
  2026-12-26, clock fed 1970 to 2100); the installer tests weren't run
  under a shifted system clock.
- **`--dry-run` refuses whenever stdin or stdout isn't a terminal**
  (piped, redirected, `ssh` without `-t`), as root too; it does not
  refuse under `sudo -u` at a terminal (**Verified**, PaulBlart
  2026-12-26, WSL with `nobody`; the real account at the bench is owed).
- `schedule.times` entries are validated at start (fixed 2026-12-25, M-1):
  each must parse as `next_run` always parsed it (`int()` either side of one
  colon, 0-23 and 0-59), so `"7:00"` and `" 07:00 "` still load. A bad entry
  used to crash-loop the service. **Verified** (tests).
- **systemd sandbox** (2026-12-25, Linny): `ProtectSystem=strict` etc.;
  `systemd-analyze security` 2.0. A custom `state_file` outside the state
  directory needs a `ReadWritePaths=` drop-in. On systemd 257
  `ProtectClock=yes` didn't restrict devices; it's left out anyway.
- **meshtasticd's TCP API (port 4403) listens on all IPv4 addresses,
  unauthenticated, with no bind setting** (PaulBlart, 2026-12-25, from
  meshtasticd's source); SECURITY.md tells operators to firewall it.
- Shell scripts must keep LF line endings (README "Development notes").
  **Verified** (stated in the README).

## Developed expertise

- The radio send path waits `post_send_delay_seconds` (default 5) after
  submitting before closing the interface, because closing too early delayed
  delivery on a Seeed XIAO nRF52840 kit. **Verified** (README tested-hardware
  table and the tests in `tests/test_send_messages.py`).
- The Waveshare SX1262 LoRa/GNSS HAT is recorded in the README as unsuitable:
  messages of 80 characters or more didn't reach a second node. **Verified**
  (README).

## Hypotheses to test

- Raspberry Pi OS on Debian Trixie ships Python 3.13, so the code must stay
  compatible with 3.13 while development runs 3.14. **Verified** by the
  human, 2026-12-19: the Pi runs 3.13 (Trixie); `requires-python = ">=3.13"`.
- `meshtastic` may call `sys.exit` on some failures, which is why
  `check_radios.run_checks` catches `SystemExit`. **Verified** 2026-12-19
  (Snakey) in meshtastic 2.7.11: with no serial port found,
  `serial_interface.py:49` calls `util.our_exit`, which calls `sys.exit`
  (`util.py:324`).

## Contesta's audit (2026-12-25)

**Verdict: green, sound overall; one test hollow, a few gaps.** Commit `4640306`
on `development`, clean tree. Every documented command passed on both
platforms; 65 of 72 mutants were killed.

**Runs** (README "Development notes" commands, run as written):

| Platform | Command | Result | Exit |
|---|---|---|---|
| Windows 11, Python 3.14.10, pytest 9.2.0 | `.venv\Scripts\python -m pytest` | 448 passed, 16 skipped (15 "needs Linux and bash", 1 "shellcheck not installed"), 33 subtests passed | 0 |
| same | `ruff check .` / `ruff format --check .` / `mypy` | all checks passed / 32 files formatted / no issues in 19 files | 0 / 0 / 0 |
| WSL Debian 13.5, Python 3.13.5, fresh copy in `/tmp`, fresh `.venv` from `requirements-dev.txt`, as root | `.venv/bin/python -m pytest -rs` | 464 passed (installer tests and shellcheck 0.10.0 included) | 0 |
| same | `ruff check .` / `ruff format --check .` / `mypy` | all checks passed / 21 files formatted / no issues in 19 files | 0 / 0 / 0 |

Each run once; no flakes. No hollow patterns found by scan (no test without
an assertion, no constant assertion, no `try` in a test, no unexplained
skips; the only skips are the Linux-only installer tests on Windows).

**Mutants** (each applied alone to a scratch copy; Python on Windows, shell
in a WSL `/tmp` copy with pytest run as `nobody`, so a broken root prefix
couldn't touch real paths):

| ID | Change | Result |
|---|---|---|
| M01-M10 | `load_config`: `schedule.times` list check and entry check removed; `_parse_hhmm` accepts 24:00 and :60; zero-length window; interval 0; attempts 0; negative delay; post-send delay -0.5 and `true` | all killed |
| M11-M16 | `next_run`: `>=` for times and window slots; no UTC normalisation (spring-forward gap); yesterday's window ignored; window end inclusive; plain interval in wall-clock arithmetic (fall back) | all killed |
| M17-M21 | `_fit` exact fit refused, oversize first part dropped, stops at first misfit; `_truncate` with `"replace"`, and by characters not bytes | all killed |
| M22 | `build_message` default `max_bytes` 200 to 180 | **survived** |
| M23-M26 | duplicate guard: negative age blocks; default 300 to 30; `--once` records; boundary `<=` | all killed |
| M27-M33 | API key over http; host-only origin match; no default port; `allow_redirects=True`; relative redirect not joined; key decided once for the original URL; redirect cap +2 | all killed |
| M34-M38 | `_render_field` without `_clean_text`; other C0 kept; CRLF to two spaces; renderer failures propagate; alerts not deduplicated | all killed |
| M39, M41-M43 | `read_gpsd`: 2D fix refused; no line cap; mode type unchecked; `RecursionError` not caught | all killed |
| M40 | `read_gpsd`: `if not chunk: break` disabled (gpsd closing not detected) | **survived** (suite 15 s slower: reads `b""` until the real 15 s deadline) |
| M44 | `lora_hint`: pyserial `errno.EACCES` branch removed | killed |
| M45 | `lora_hint`: `isinstance(exc, PermissionError)` branch removed | **survived** |
| M46-M49 | 429 and 500 not retried; `with_retry` one call short; radio retry resends submitted messages | all killed |
| M50-M52 | unknown severity dropped; exclude case-sensitive; pressure trend needs 3 h | all killed |
| M53-M56 | moon reference +12 h, +24 h; moon phase boundaries shifted; sun refraction 90.5 | all killed (M53, M54 by `test_sun_moon.py` alone; M56 only by the golden message tests) |
| M58 | `build_alert_message` default `max_bytes` 200 to 180 | **survived** |
| M59 | default `time_zone` UTC to America/Denver | killed |
| S01-S09 | install.sh: dialout config regrouped; no `-g` for a surviving group; no `--upgrade`; failed radio check continues; no root check (both scripts); uninstall.sh chgrp of any group, chgrp before purge; no world-readable warning | all killed |
| S10 | uninstall.sh: `systemctl disable --now` to `disable` (service left running) | **survived** |
| S11 | install.sh: unit file `install` line deleted | killed, but **only by shellcheck** (SC2034, `UNIT_DIR` unused); no behavioural assertion |
| S12 | install.sh: radio check `runuser -u root` | **survived** |
| S13 | install.sh: `python3-venv` dropped from `apt-get install` | **survived** |
| S14 | uninstall.sh: `userdel` never runs | killed |

**Gaps** (who should fix):

- **Hollow, should fix (Snakey):** `tests/test_message_building.py:328`
  `test_build_message_default_limit_is_200_bytes` can't tell 200 from 180
  (M22): with its data the output is the same at both limits. Build parts
  whose join is exactly 200 bytes (and one of 201), call `build_message`
  without `max_bytes`, and assert the full 200-byte string is kept and the
  201-byte case drops the last part. Same for `build_alert_message`'s
  default (M58): an alert text of 200 and 201 bytes, no `max_bytes`, assert
  exact output. Low operational risk (callers always pass the limit), but the
  test name claims more than it checks.
- **Fragile, should fix (Snakey):** `tests/test_gpsd.py:41`, the fake
  treats an exhausted script as gpsd closing, so `test_connection_closed_raises_runtime_error`
  (`:141`) passes whether or not `read_gpsd` detects the close (M40). Make
  an exhausted script fail the test (raise `AssertionError` in `recv`),
  script the close explicitly as `b""` followed by a usable TPV, and assert
  `RuntimeError` and that the TPV was never read (`sock.chunks` still holds
  it). Consider a `time.monotonic` patch so no gpsd test can wait on the real
  clock.
- **Missing, should (Snakey):** `lora_hint` with a `PermissionError` that
  has no errno (`PermissionError("Permission denied")`) must give the
  dialout hint (M45); today's PermissionError test carries `errno.EACCES`,
  so the `isinstance` branch is untested.
- **Missing, should (Linny):** `tests/test_install_scripts.py`, uninstall
  must stop the service: assert `systemctl disable --now ozo-meshtastic-tw.service`
  is in the calls (S10), and that it isn't when the `systemctl list-unit-files`
  stub fails (needs a stub switch).
- **Missing, should (Linny):** fresh install must copy the unit: assert
  `install -m 0644 <repo>/systemd/ozo-meshtastic-tw.service <root>/etc/systemd/system/`
  appears before `systemctl daemon-reload` and `systemctl enable` (S11).
- **Missing, should (Linny):** the radio check must run as the service user:
  assert the exact call `runuser -u ozo-meshtastic -- <root>/opt/ozo-meshtastic-tw/venv/bin/python <root>/opt/ozo-meshtastic-tw/check_radios.py --config <root>/etc/ozo-meshtastic-tw/config.json`
  (S12); as root, the check would hide the dialout problem it exists to find.
- **Note (Linny):** the `apt-get install` package list isn't asserted (S13);
  one assertion on the exact call would cover it.
- **Note (Snakey):** moon quarter tolerance 40-60 % (the code gives 52 and
  56 at the published quarters) is wide but still killed a 12-hour error in
  the reference; 6-hour sampling in the cycle test is fine (every phase lasts
  over 3 days). Phase-boundary placement is pinned only by golden message
  tests, not by `test_sun_moon.py`.
- **Note, for Snakey (code, not tests):** `time_zone` isn't validated by
  `load_config`; a bad zone fails in `main` with `ZoneInfoNotFoundError`
  (still at startup, before the loop). No test covers that error path.

**What was read:** all of `tests/` in full or by test list plus the files
the mutants exercised (`test_install_scripts.py`, `test_next_run.py`,
`test_sun_moon.py`, `test_gpsd.py`, `test_schedule_validation.py`,
`test_check_radios_hints.py`, `conftest.py`, most of `test_load_config.py`
read in full; `test_broadcast.py`, `test_nws.py`, `test_message_building.py`,
`test_modes.py`, `test_check_radios.py`, `test_send_messages.py`,
`test_service_unit.py`, `test_nws_api_key.py` sampled and judged through the
mutants); `install.sh`, `uninstall.sh` and the risky parts of
`ozo_meshtastic_tw.py` and `check_radios.py` in full. Not run: the Debian
13 lab VM (WSL Debian gave Python 3.13 faithfully), any live test (none
exist), the real installers.

## Contesta's second audit (2026-12-25, D8 changes)

**Verdict: green, sound.** On 0a8a8f4: Windows 509 passed, 26 skipped; WSL
Debian 535 passed as uid 1000; Ruff and mypy clean. 34 targeted mutants
(P01-P21 Python, S01-S13 installer): 31 killed. Survivors: P05 (no `fold=`,
equivalent: timedelta arithmetic resets `fold`), P17 (`if not node:`,
equivalent: Meshtastic reserves node numbers 0-3, mesh.proto and
firmware `NodeDB.cpp` `NUM_RESERVED`), S09 (record `chmod 0644`; closed by
Linny in d7bfe96 with umask 077/000 subtests). Gap M2 (D8.7 `status=ok`
end to end) closed by Snakey in 35a0992.

Mutants (each alone, scratch copies): P01 deprecation warning demoted to
debug, P02 dict converted locally but config keeps the dict, P03 values
used instead of keys, P04 `fold=local.fold`, P06 `fold=1`, P07-P09 one
bidi range or U+061C dropped, P10 C1 range short by U+0084, P11 NEL not
spaced, P12 U+2029 not spaced, P13/P14 TypeError/ValueError not caught in
the `time_zone` check, P15 check removed, P16 empty zone becomes UTC, P18
LoRa WARN on stdout, P19 no return after WARN, P20 `info.get("user", {})`,
P21 WARN as failure: all killed. S01 `o-r`, S02 `-perm -o=r`, S03
`-perm -o=rwx`, S04 `chmod 0640`, S05 no pip upgrade, S06 no `--upgrade`
on pip, S07 no `.previous`, S08 rotate without `cmp`, S10 freeze without
`--all`, S11/S12 log lines removed, S13 `cp` for `mv`: all killed.
Survived: P05, P17 (equivalent), S09 (now killed). Follow-up mutants by
Snakey on M2: `partial` status, INFO instead of WARNING: both killed.
