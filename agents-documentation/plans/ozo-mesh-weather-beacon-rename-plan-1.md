# Rename OZO Meshtastic Time and Weather to OZO Mesh Weather Beacon

Status: **Done** 2026-12-25, steps 1-3 (GitHub repo, clone folder, Orchestrator files, README, docs; step 3.2-3.3 code by Snakey). Step 2.3 (a clone on the OZO Linux Lab VM, if any) not checked; the GitHub redirect keeps it working. Step 4 waits for the next release.

**Approved by the human 2026-12-19**, with the NOAA User-Agent change (step 3.3). Decision: the repo's
DECISIONS.md, D7. Why: Meshtastic's trademark policy forbids its marks in
third-party product names (Lawra, 2026-12-19).

## Goal

The product, repo and folder are called OZO Mesh Weather Beacon
(`OZO-Mesh-Weather-Beacon`), and the README says it works with Meshtastic.
Nothing an operator relies on changes: the deployed Pi in Denver keeps
running untouched, and it upgrades as usual at the next release.

**Unchanged on purpose (the public interface, D7):** the service and unit
name `ozo-meshtastic-tw`, `/opt/ozo-meshtastic-tw`,
`/etc/ozo-meshtastic-tw/config.json`, the service user, config keys,
command-line options, the script file names (`ozo_meshtastic_tw.py`,
`check_radios.py`) and message formats. These describe what the software
talks to, not the product's name, and changing them would break the
existing install. Lawra rated system identifiers lower risk.

**Order against the standardize plan:** this comes first, before B2
(licence), B3 (the new `.venv/` goes in the renamed folder) and Part F
(docs), so they use the new name. Parts that have already started are
unaffected.

## Step 1: GitHub (consultant, after approval)

1. Run the `coordinate` skill (the folder and `projects.txt` are shared).
2. `gh repo rename OZO-Mesh-Weather-Beacon -R
   onezeroone-dev/OZO-Meshtastic-Time-and-Weather --yes`. GitHub redirects
   the old URL for web, clone and release links, as long as no new repo
   takes the old name (we never reuse it).
3. Update the repo description to name OZO Mesh Weather Beacon and say
   "works with Meshtastic radios".
4. Read the settings back (private reporting, immutable releases):
   renaming shouldn't change them.

## Step 2: This machine (consultant)

1. Rename the clone folder to `OZO-Mesh-Weather-Beacon`, and set its
   remote to `git@github.com:onezeroone-dev/OZO-Mesh-Weather-Beacon.git`.
   Close any editor or terminal open in the folder first. The old root venv
   (ignored) would break, because its scripts hold the old path; B3 replaces
   it with `.venv/` anyway, and Snakey recreates it after the rename.
2. In Orchestrator, in the same commit: `projects.txt` (folder and URL),
   `global-projects/ozo-electronics/OVERVIEW.md` (software projects list),
   `standards-tracker.md` (row name), `labs/ozo-linux-lab.md` (projects
   list) and `claude/STATUS.md`. History in HISTORY.md and older entries
   stays as written.
3. **OZO Linux Lab:** if the Debian 13 VM has a clone, update its remote
   (`git remote set-url`); the redirect keeps it working meanwhile.

## Step 3: In the repo, on `development` (consultant; Snakey for code)

1. **README:** title `# OZO Mesh Weather Beacon`; the first paragraph says
   it broadcasts GPS time and NOAA weather over a Meshtastic mesh, and that
   it was called OZO Meshtastic Time and Weather until v1.0.0 (so people
   from the blog post find it). The "latest release" link uses the new URL.
2. **systemd unit `Description=`:** "OZO Mesh Weather Beacon broadcaster".
   Cosmetic; the unit's name stays.
3. **NOAA User-Agent default** (`ozo_meshtastic_tw.py:466` and
   `config.example.json`): from `OZO-Meshtastic-Time-and-Weather` to
   `OZO-Mesh-Weather-Beacon`. It's sent to NOAA, so it's part of the name.
   Existing configs that set `user_agent` keep their value. A unit test
   checks the default (it fails on the old code). Approved by the human.
4. **agents-documentation:** the current-facing files (README, PLAN,
   STATUS, KNOWLEDGE, the repo's `CLAUDE.md` if it names the product) use
   the new name. DECISIONS.md, LOG.md and the two existing plans keep their
   wording and file names as history; new plans are named
   `ozo-mesh-weather-beacon-<subject>-plan-<n>.md`.
5. Run the unit tests (`python -m unittest discover -s tests -v`) and,
   after the edits, scan for control characters and line endings.

## Step 4: Release and the blog post (later, with the human)

No release just for the rename. It ships in the next release with the
GPL-3.0-only switch and the standardize plan's fixes (version number by
`releases-and-publishing.md`; the human decides when). The release notes
say: renamed, licence now GPL-3.0-only, nothing to change on an installed
Pi beyond the usual upgrade. After that release, the human and the
consultant update the onezeroone.dev post together (Claude drafts, the
human publishes).

## Teammates

Lawra already advised (D7). Snakey for step 3.3's code and test. Commela
reviews the README wording in the standardize plan's Part F, as already
planned. No security change, so no PaulBlart.

## Risks

- **The old name is taken later by a new repo:** the redirects stop.
  Low risk; we never reuse it.
- **Something hard-codes the old folder path:** the grep in step 2 finds
  none in Orchestrator's hooks or tools (checked 2026-12-19).
- **The Pi:** unaffected until it upgrades, and the upgrade path is
  unchanged.
