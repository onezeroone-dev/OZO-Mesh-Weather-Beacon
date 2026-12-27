# Threat model

How this file is used: `~/Git/Orchestrator/claude/knowledge/security-reviews.md`.
Risks accepted for every software project:
`~/Git/Orchestrator/claude/knowledge/accepted-risks.md`.

Agreed with the human: 2026-12-26. Last security review: 2026-12-26 (rounds 1 and 2, pre-release).

**Inherits from:** none (OZO Electronics has no shared model, by the human's decision of 2026-12-26: its members share no attacker)

**Tier:** Published: other people download a release and run `sudo ./install.sh` on their own Raspberry Pi or other Debian host. The service listens on no network port and holds nobody else's data.

Drafted on 2026-12-26 with the code open (`development` after version
1.0.0). "D5" and the like are entries in [DECISIONS.md](DECISIONS.md).
Words used here: the **operator** installs and runs the beacon; the
**host** is their Raspberry Pi or other Linux computer; the **radio** is
their Meshtastic node; the **mesh** is everyone in radio range on the same
channel; the **service account** is `ozo-meshtastic`.

## Worth protecting

- **Root on the operator's host.** The installer runs as root and, as
  root, installs packages with `apt` and `pip`. Whoever controls what it
  installs controls the host.
- **What goes on the air under the operator's node name, and how often.**
  A mesh is shared, slow and public. A false weather alert, misleading
  text or a flood of messages reaches every listener.
- **The radio.** The service account can do to the radio whatever its
  owner can: read its channel keys, change its settings, send as it.
  Meshtastic's serial and TCP interfaces have no send-only mode.
- **The configuration file:** the operator's coordinates, the email
  address in the NOAA contact string, and the optional NOAA API key. The
  coordinates are never sent over the mesh.
- **Other serial devices on the host.** The `dialout` group opens all of
  them, not just the radio.

Not worth protecting: any one broadcast. A beacon that misses a broadcast
or stops has cost nothing, and the README says not to rely on it for
safety.

## In scope

- **Someone who can change what the installer installs:** a new or
  replaced version of a Python dependency on PyPI, or of anything those
  depend on. They start with nothing on the host. Their code runs as root
  during the install and as the service account afterwards. Versions
  aren't pinned (row 1).
- **Whatever answers at `noaa.api_url`.** The service puts text from the
  answer on the air and follows the links in it. By default that is
  `api.weather.gov` over HTTPS, with the certificate checked. A malformed
  or hostile answer must not crash the service, make it send more often,
  put control characters on the air, or send the API key anywhere but the
  configured host.
- **Another computer on the operator's network.** The service gives it
  nothing to connect to. In scope: anything this repo does or documents
  that opens a port. Today that is meshtasticd's port 4403 (TCP mode),
  which accepts anyone who reaches it (row 4), and gpsd's port 2947 if
  the operator opens it.
- **The mesh's other users, narrowly.** As listeners: nothing may make the
  beacon send more often than its schedule, or send text that didn't come
  from its own calculations or the configured weather source. As senders:
  while the radio is open, the Meshtastic library reads what the radio
  hands it, which includes data from other nodes. The beacon never acts
  on, repeats or answers any of it. A change that makes it do so is a new
  entry point and needs a new review.
- **The service account, once taken over** through a dependency or
  hostile data. It starts inside the unit's sandbox. In scope: getting
  from there to root, to files outside its state directory, or into
  something that survives a reinstall.
- **Another account on the host that isn't an administrator, narrowly.**
  Only where the installer (as root) or the service reads, writes or
  changes permissions through a path such an account controls by default,
  and the attack works every time, with no race to win.
- **The installer and uninstaller doing harm by themselves:** deleting or
  re-owning a file they didn't create, or leaving the host half-installed.
  No attacker needed; it counts because they run as root.

## Out of scope

- root, anyone who may use `sudo`, and code already running as the
  operator's own account (accepted-risks entry 1). That covers the folder
  the release was unpacked in and the environment the installer is started
  with (row 3).
- Physical access to the host, its storage card, the radio or the cable
  between them.
- **Meshtastic's own design.** On a channel with the public default key,
  anyone can read every message and send under any name, so nobody can
  prove a message came from the beacon. Also out: jamming, the radio's
  firmware, and meshtasticd's API having no sign-in. The repo's part is
  telling operators (SECURITY.md), not fixing them.
- False GPS signals over the air, and the real weather service publishing
  wrong data. The beacon relays; it doesn't verify.
- A compromise of Debian's or Raspberry Pi OS's package archive, of PyPI
  as a whole, or of GitHub. Someone who can publish releases as the
  author: a release carries no signature or checksum, and nothing in the
  repo can check itself.
- Other accounts on the host, for the rest: talking to gpsd or meshtasticd
  on `localhost`, members of `dialout`, anything that needs a race, and
  finding out whether the service is running.
- Stopping, delaying or silencing the beacon. **Reopen when** someone
  relies on the beacon for warnings.
- An operator who goes against the documentation: runs the service as
  root, opens the configuration file to other users, adds accounts to
  `dialout`, leaves port 4403 open, or points `api_url`, `gpsd_host` or
  `tcp_host` at a machine they don't control.

## Safety mechanisms

Reviewed for bugs, not hardened (accepted-risks entry 2).

- **The duplicate guard:** `last_sent.json` and
  `schedule.min_interval_seconds`, so a restart loop doesn't flood the
  mesh. `--once` ignores it, and the service account can delete the file.
- **Start-up checks of the configuration** (`load_config`), so a mistake
  stops the service with a message; the unit waits 30 seconds between
  restarts.
- **Sending:** a retry never resends a message the radio already took;
  three seconds between messages; whole fields are dropped to stay inside
  `max_message_bytes`.
- **Honest labels:** a failed lookup leaves out only its own fields, an
  old observation is left out, and system-clock time is sent as
  `SYSTEM CLOCK-NOT GPS`.
- `--dry-run` runs only from an interactive terminal; `--check` and
  `check_radios.py` transmit nothing.
- **The installer:** the root check, the radio check as the service
  account before the unit is installed, an existing configuration kept,
  its group repaired, the unit enabled but not started, and the warning
  when `OZO_MTW_ROOT` is set. The uninstaller keeps the configuration
  without `--purge`.
- **The installed-versions record** (`requirements-installed.txt`). It
  shows what an upgrade changed; it proves nothing about where a package
  came from.
- **The tests:** installer tests run only under the `OZO_MTW_ROOT` prefix
  with every system command replaced.

Not safety mechanisms: the unprivileged service account and the unit's
sandbox (`SocketBindDeny=any` included); the configuration file's owner,
group and mode, and the installer's `chmod o-rwx`; the API key rule
(HTTPS only, the configured host and port only, decided again at every
redirect); certificate checking on HTTPS; removing control and
text-direction characters before sending; the size limit on a line from
gpsd; and upgrading `pip` before it installs anything else. They are
security controls. A way around one is a finding only when it works for
an attacker who is in scope above.

## Accepted risks

Decided by the human on the dates shown. The reopening conditions were
agreed on 2026-12-26.

| # | Risk accepted | Why | Accepted | Reopen when |
|---|---|---|---|---|
| 1 | The installer runs `pip` as root and takes the newest version of every Python dependency from PyPI on each run, with no pinned version, hash or lock file (D5; rated Medium as M-3 on 2026-12-25; D8.1, D8.2). | The human's choice: installs follow upstream fixes without a release of this repo. Lighter steps were taken: the installed-versions record, `pip-audit` advice in SECURITY.md, `pip` upgraded first (D8.16), Dependabot alerts (D8.12). | 2026-12-19; M-3 answered 2026-12-25 | An upstream release breaks a deployed host, or the supply-chain risk is rated high (D5); a package in the installed list is reported malicious or taken over; the installer starts to run unattended (a timer, an automatic update); `requirements.txt` gains a dependency. |
| 2 | **Deferred, not accepted:** `pip` may build a dependency from source, which runs that package's build code as root. `--only-binary=:all:` would stop that build step and nothing else: an installed package's own code still runs as root when the installer next starts the virtual environment's Python (row 1) (D8.1). | Nobody has checked that every dependency has a ready-built package for the Raspberry Pi; without one the install would fail. | Deferred 2026-12-25 | The bench check shows whether every dependency has one (D8). Then the human decides, and this row leaves the table or becomes an accepted risk. |
| 3 | The published installer and uninstaller honour `OZO_MTW_ROOT`, a test-only prefix for every path they touch (D8.4). | The installer tests need it. It's empty by default and warns when set, and setting it means controlling root's environment, which is out of scope. | 2026-12-25 | Something starts the installer with an environment passed on from a less trusted party (a package script, a one-line web installer, a pipeline), or the variable starts to do more than prefix paths. |
| 4 | In TCP mode, meshtasticd's port 4403 accepts anyone who reaches it, and this repo handles that by advice only (SECURITY.md; rated Medium as M-2 on 2026-12-25). | meshtasticd is other people's software, and this repo neither installs nor configures it. A warning from `--check` when the port answers on a non-local address would be new code and a false alarm behind a firewall on another device. | 2026-12-26 | meshtasticd gains a bind address or a sign-in, or this repo starts to install or configure meshtasticd. |
| 5 | The service account controls the whole radio (channel keys, settings, sending) and, through the `dialout` group, every serial device on the host. | No fix exists today: Meshtastic has no send-only client, and nothing tested limits the unit to the radio's own device. | 2026-12-26 | Meshtastic offers a send-only client, or a way to limit the unit to the radio's own device is found that survives the bench check. |

## Noted, no change

- **Informational (N-1), review of 2026-12-26:** a lone UTF-16 surrogate
  in any text of the weather answer (JSON allows `"\ud800"`) makes the
  whole cycle fail with `UnicodeEncodeError`, time field and alert
  included, every cycle while it lasts. Precondition: control of the
  answer at `api_url`. Out of scope as an attack (silencing the beacon);
  it breaks the "a failed lookup leaves out only its own fields" safety
  mechanism. One more range in `CONTROL_OTHER` would end it.
- **Informational (N-2):** `_clean_text` keeps invisible characters that
  aren't controls: zero-width space and joiners, U+2060, U+FEFF, soft
  hyphen, U+180E, U+FFF9 to U+FFFB and the tag characters U+E0000 to
  U+E007F. Precondition: control of the answer. They cost bytes and can
  hide text from a human reader; they can't reorder or break a line.
- **Informational (N-3):** links and redirects in the answer are
  followed to any http or https host, including the host itself and the
  operator's network, and from https down to http. Precondition: control
  of the answer. Gain: requests without a body to an address of the
  attacker's choice, seen only as a failed lookup unless the reply is
  JSON in the forecast's shape. No change: limiting links to the
  configured host would break the beacon the day NWS moves a link.
- **Informational (N-4):** `--only-binary` (row 2) would stop build code
  only; installed packages still run code as root at `install.sh:69` and
  on each re-run. On 32-bit Raspberry Pi OS, piwheels.org may be a second
  package source (to confirm at the bench check).
- **Informational (N-5), fixed 2026-12-26:** the installer used to set
  `/etc/ozo-meshtastic-tw` and `/opt/ozo-meshtastic-tw` back to 0755 on
  every run, undoing a mode the operator had tightened. It now leaves
  existing folders' modes alone, except that it removes write access for
  group and others (`install.sh:50` and `:52`), because root runs `pip`
  in the `/opt` one; it does the same inside an existing virtual
  environment (`install.sh:56`) before running its Python. That can't undo
  a file already swapped: delete the `venv` folder and re-run if it was
  really exposed. If the service account can't enter a folder, the
  installer stops and says so. No attacker.
- **Informational (N-6):** a config whose group is `dialout` is left
  alone (`install.sh:87`), so every `dialout` member can read the
  coordinates, the email address and any key. Only an operator's own
  `chgrp` produces that state. Out of scope (against the documentation).
- **Informational (N-7):** the installer's radio check (`install.sh:100`)
  runs the Meshtastic library as the service account outside the unit's
  sandbox, once per run. Precondition: a dependency already taken over,
  which by then has run as root (N-4).
- **Informational, round two:** with requests 2.34.2 a redirect to
  `https://<host>:<port>\x` makes `requests.get` raise `ValueError`; the
  lookup fails and nothing is sent. Same before and after the F-1 fix.
- **Informational, a gap in verification:** the sandboxed unit has never
  run with a real serial radio; its system-call filter was tried on a test
  machine without one. No precondition. Reviews of 2026-12-25 and
  2026-12-26; the bench check before the next release closes it.
- **Not on record (I-3, I-5):** the review of 2026-12-25 left no report,
  and nothing kept says what these two were or what became of them (D9).
- Fixed, for reference: M-1, M-2 (by documentation; what is left of it is
  row 4), L-1 to L-4, I-1, I-2, I-4, I-7 to I-10 (commits `c874047`,
  `4640306`, `91c3687`, `2941e2c`, `0a8a8f4`; D8). From the review of
  2026-12-26: F-1 (Low: a backslash in a link or redirect sent the API
  key to another host; D10) and I-6 (the README's `--dry-run` advice;
  `--dry-run` refuses whenever it isn't at a terminal, as root too).
