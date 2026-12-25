# Knowledge

Labels: **Verified** (observed or tested, with evidence) · **Inferred**
(reasoned, not tested) · **Hypothesis** (to be tested)

## Environment and commands

- **Test command** (from the repo root): `.venv\Scripts\python -m pytest`
  (Linux: `.venv/bin/python -m pytest`). Setup: `py -3.14 -m venv .venv`, then
  `.venv\Scripts\python -m pip install -r requirements-dev.txt` (dev tools
  pinned there; deployed deps in `requirements.txt` stay unpinned, D5).
  Lint and types: `ruff check .`, `ruff format --check .`, `mypy` (settings
  in `pyproject.toml`). **Verified** 2026-12-25: Windows 3.14 393 passed,
  10 skipped (Linux-only installer tests); WSL Debian 3.13.5 403 passed.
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
