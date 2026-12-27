# Decisions

Append-only. Newest at the bottom. To change a decision, add a new entry that
supersedes the old one, and note that in the old entry.

## D1: Work on branch development for onboarding (2026-12-04)

- **Decision:** Onboarding work (agent documentation, review findings and any
  later fixes) happens on the `development` branch, decided by the human.
- **Alternatives:** Working directly on `main`; a separate feature branch per
  milestone.
- **Why:** Keeps `main` matching the released version 1.0.0 while the project
  is reviewed, and fits the human's habit of squash-merging into `main`.
- **Revisit if:** The human wants per-milestone branches, or the onboarding
  work is merged and finished.

## D2: Standardize before development; supersede the onboarding plan (2026-12-19)

- **Decision (the human):** the standardize plan brings the repo to the full
  standards-tracker row (house files, tests, Contesta, docs, licence,
  security, credits) before development continues. Must fixes found are
  fixed in it; should fixes and nits go to the backlog. It supersedes the
  onboarding plan, which was never approved and is kept for its findings.
- **Alternatives:** house files only (quicker, reviews later); fix every
  should fix too (much longer).
- **Revisit if:** the plan stalls on the licence; its other parts don't
  depend on it.

## D3: Support Python 3.13 and up (2026-12-19)

- **Decision (the human):** the Pi runs Raspberry Pi OS on Debian Trixie,
  Python 3.13. `requires-python = ">=3.13"`; development uses 3.14.
- **Revisit if:** a deployed Pi runs an older Python.

## D4: Development venv in `.venv/`, not the repo root (2026-12-19)

- **Decision (the human):** move the ignored venv (`Lib/`, `Scripts/`,
  `Include/`, `pyvenv.cfg`) to `.venv/`. Onboarding S-1.
- **Why:** tools walk into third-party code in the repo root.
- **Revisit if:** never; it's a local workflow change only.

## D5: Deployed dependencies stay unpinned (2026-12-19)

- **Decision (the human):** onboarding M-2 (a constraints file for
  `install.sh`) is not adopted; installs keep taking the newest versions.
- **Alternatives:** a tested constraints file, so every Pi gets the same
  `meshtastic` version.
- **Revisit if:** an upstream release breaks a deployed Pi, or PaulBlart
  rates the supply-chain risk high (the human decides).

## D6: GPL-3.0-only from the next release; v1.0.0 also offered under it (2026-12-19)

- **Decision (the human, on Lawra's recommendation):** the next release is
  licensed GPL-3.0-only, following the new house default
  (`claude/knowledge/copyright-and-licensing.md`). `LICENSE` becomes the
  unmodified https://www.gnu.org/licenses/gpl-3.0.txt; the README License
  section and each `.py` file get Lawra's wording (standardize plan, Part A).
  The README also says the copyright holder makes v1.0.0 available under
  GPL-3.0-only, so either licence may be used for it.
- **Why:** `meshtastic` is GPL-3.0-only and `requests`, `tzdata` and
  `packaging` are Apache-2.0 (or dual); in the FSF's view none combines with
  GPL-2.0-only. Every dependency fits GPL-3.0 (Lawra read the venv metadata,
  2026-12-19). v1.0.0's exposure was low and contested (no court has said
  whether a Python import makes a combined work); the extra offer for
  v1.0.0 ends the doubt.
- **Alternatives:** stay GPL-2.0-only with an exception; GPL-3.0-or-later.
- **Revisit if:** never for v1.0.0 and later (past releases keep their
  licence); a dependency changes to a licence GPL-3.0 can't take.

## D7: Rename to OZO Mesh Weather Beacon (2026-12-19)

- **Decision (the human):** rename the product and repo so the name no
  longer contains "Meshtastic". The new name is **OZO Mesh Weather Beacon**
  (chosen the same day; repo `OZO-Mesh-Weather-Beacon`). The README says
  it works with Meshtastic.
- **Why:** Meshtastic's trademark policy (checked by Lawra, 2026-12-19)
  forbids its marks "in either the primary or secondary branding of any
  third party product or service names", and its example ("BigCo Project
  Thing") has this name's shape. The project is young (one onezeroone.dev
  post, probably one deployment, in Denver), so a rename costs little now.
- **Backwards compatibility:** system identifiers (`ozo-meshtastic-tw`,
  install paths, service and user names, config keys) are the public
  interface and stay unchanged unless the human decides otherwise (even
  where they still say "meshtastic"); GitHub
  redirects the old repo URL. The rename also touches `projects.txt`, the
  clone folder, the global project files, the standards tracker and the
  onezeroone.dev post.
- **Alternatives:** ask Meshtastic for permission (one email, refusal
  possible); keep the name and accept the risk.
- **Revisit if:** Meshtastic grants a licence for the name.

## D8: Answers to the standardize plan's open questions (2026-12-25)

- **Decision (the human, on the consultant's recommendations):**
  1. **M-3:** the installer writes a `pip freeze` record in
     `/opt/ozo-meshtastic-tw`, and SECURITY.md advises `pip-audit`.
     `--only-binary=:all:` waits for the bench check (armhf wheels untested).
  2. Re-running `install.sh` upgrades the Python deps (`--upgrade`):
     confirmed. The freeze record shows what changed.
  3. `ProtectSystem=strict` stays; a custom `state_file` needs a
     `ReadWritePaths=` drop-in (documented).
  4. The `OZO_MTW_ROOT` installer test seam is accepted.
  5. `schedule.times` as a JSON object is accepted again (keys used as
     times, as v1.0.0 did) with a deprecation warning, for backwards
     compatibility.
  6. A fixed time fires once only, also in the repeated autumn hour.
  7. A dropped malformed NWS field keeps `status=ok` (WARNING logged); no
     new status value, so log parsers keep working.
  8. `check_radios`: a radio whose `getMyNodeInfo()` is None reports WARN.
  9. Mesh text also loses C1 controls and bidi overrides.
  10. `noaa.api_key` goes only to `api_url`'s own host (strict rule kept).
  11. I-7: the installer also removes world read (`chmod o-r`) from an
      existing config, and logs it.
  12. Dependabot alerts on.
  13. The old root venv is deleted (done 2026-12-25).
  14. `time_zone` is validated in `load_config` with a clear message.
  15. Release: decided after Part F and the rename; the bench check comes
      first.
  16. (Same day, from Linny's and Snakey's findings.) The installer also
      upgrades the venv's pip before the dependencies (Debian's pip 25.1.1
      had six advisories and runs as root against PyPI).
  17. 11 widened: `chmod o-rwx`, so a world-writable config loses world
      write too.
  18. Unicode line breaks (U+2028, U+2029, NEL) in mesh text become
      spaces, like ordinary line breaks.
- **Why:** backwards compatibility first (5, 7), cheap hardening where the
  cost is low (1, 9, 11, 12, 14, 16, 17), and an audit trail for upgrades
  (1, 2). Note on 6: Snakey showed the old code already fired once
  (timedelta arithmetic resets `fold`); the fix makes it explicit.
- **Revisit if:** the bench check shows armhf wheels for every dependency
  (then reconsider `--only-binary`).

## D9: Threat model agreed (2026-12-26)

- **Decision (the human, each as the security reviewer recommended):**
  [THREAT-MODEL.md](THREAT-MODEL.md) is agreed. It inherits from no
  shared model.
  1. Tier **Published**.
  2. The mesh's other users are in scope narrowly: nothing may make the
     beacon send more often or send other text, and it never acts on what
     it receives.
  3. Whatever answers at `noaa.api_url` is in scope; the real weather
     service being wrong is not.
  4. Other accounts on the host that aren't administrators are in scope
     narrowly (a path they control by default, no race to win).
  5. Stopping or delaying the beacon is out of scope, until someone
     relies on it for warnings.
  6. The reopening conditions for accepted risks 1 and 3 are agreed;
     `--only-binary` stays deferred (not accepted) until the bench check.
  7. Two new accepted risks: port 4403 is handled by advice only (what is
     left of M-2), and the service account controls the whole radio and,
     through `dialout`, every serial device.
- **Why:** Exposed would make every Medium a fix by default on a service
  that listens on nothing. Each narrowed scope matches a control that
  already exists; neither new accepted risk has a fix that doesn't add
  code or depend on other people's software.
- **Lost from the review of 2026-12-25:** it left no report. Findings I-3
  and I-5 appear nowhere in this repo's record or its history, so what
  they were is unknown. No verification round is on record for that
  review's fixes; the next review starts at `833fe17` for that reason.
- **Revisit if:** a reopening condition in the threat model is met, or
  the attack surface changes (a new entry point, privilege, listener,
  dependency or secret).

## D10: F-1 fixed: the API key rule judges a URL twice (2026-12-26)

- **Decision (the human agreed to the fix; Snakey chose the form):** the
  NOAA API key is sent only when the old rule passes (`_origin` on the
  URL as written) **and** the origin of the URL as requests prepares it
  (`_sent_origin`, from `requests.Request("GET", url).prepare().url`)
  equals the prepared `api_url`'s origin. Errors from `prepare()` mean no
  key.
- **Finding (PaulBlart F-1, Low, pre-release review 2026-12-26):**
  `urlsplit` and requests disagree on `https://other\@configured-host/x`,
  so the key went to `other`. Snakey found a second shape with no `@`:
  `https://configured-host:8443\x` (same host, another port).
- **Alternatives:** judge only the prepared URL (could grant the key
  where the old rule refused, such as `https://host\x`); refuse any
  backslash (a blacklist of one symptom). A Low is "no change" by
  default; it was fixed because `README.md:123` and `:358` promise the
  key never leaves the configured host.
- **Why this form:** it can only withhold more than the old rule, never
  grant more; operators with no key get no new code path. Verified by
  PaulBlart's round two (loopback TLS; a sweep of 3,724,998 pairs: key to
  another origin 54,691 before, 0 after; none lost) and Contesta.
- **Left as it is:** `_origin` still reads an unparseable port as the
  default port; harmless now that both readings must agree (PaulBlart).
- **I-6, same review:** the README now gives the `sudo -u ozo-meshtastic
  ... --dry-run` line and says to type it at a terminal; no code change.
- **Revisit if:** a requests or urllib3 upgrade makes the premise tests
  in `tests/test_nws_api_key.py` fail (they check where requests really
  connects).

## D11: The installer keeps folder modes, closes write access (2026-12-26)

- **Decision (the human):** a re-run of `install.sh` keeps the modes of
  the existing `/opt` and `/etc` folders, but removes write access for
  group and others, there and inside an existing virtual environment. A
  folder the service account can't enter (0700 `root:root`) stops the
  installer with a message instead of being reopened.
- **Why:** the old `install -d` undid a mode the operator had tightened
  (PaulBlart N-5), but it also closed folders left open, and root runs
  Python and pip in there. Contesta found the virtual environment itself
  was never closed (her N4).
- **Same change, a plain bug:** the script sets `umask 022`, and repairs a
  virtual environment made under a stricter one; before, an install under
  umask 027 failed with "Radio check failed".
- **Consequence:** an upgrade over a 0700 folder, which used to work, now
  stops until the operator fixes the mode.
- **Not covered:** a file already swapped, or one another account owns,
  inside the virtual environment. Cure: delete `venv` and re-run.
- **Threat-model row 2** (`--only-binary`): reworded the same day, the
  human's yes to PaulBlart's wording 1.
