# Sources

| Source | Accessed | What it established | Status |
|---|---|---|---|
| [Project README](../README.md) | 2026-12-04 | Purpose, hardware tested, install layout, test command, security notes, licence (GPL version 2) | Superseded: rewritten 2026-12-25 (Part F; GPL-3.0-only from the next release) |
| [ozo_meshtastic_tw.py](../ozo_meshtastic_tw.py), [check_radios.py](../check_radios.py) | 2026-12-04 | Architecture and behaviour (read in full) | Current |
| [install.sh](../install.sh), [uninstall.sh](../uninstall.sh), [systemd unit](../systemd/ozo-meshtastic-tw.service) | 2026-12-04 | Deployment: `/opt` venv, `/etc` config, service user and groups | Current |
| [tests/](../tests/) | 2026-12-04 | Existing 8-test unittest suite and what it covers | Current |
| `Lib/site-packages/meshtastic-2.7.11.dist-info/METADATA` (local, untracked) | 2026-12-04 | meshtastic is `GPL-3.0-only` | Superseded: root venv deleted 2026-12-25 |
| [PEP 668](https://peps.python.org/pep-0668/) | 2026-12-04 | Externally managed system Pythons; why the service must use its own venv (cited from the team standard, not re-read) | Current |
| [Python version status](https://devguide.python.org/versions/) | 2026-12-04 | Where to check supported versions before setting `requires-python` (not yet consulted for this project) | Current |
| [GNU GPL version 3](https://www.gnu.org/licenses/gpl-3.0.txt), [GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html), [GNU licence list](https://www.gnu.org/licenses/license-list.html) | 2026-12-19 | (Lawra) GPL-3.0 sections 6, 8, 11 and 15-16; Apache-2.0 fits GPL-3.0, not GPL-2.0; GPL-3.0 and GPL-2.0-only don't combine | Current |
| Meshtastic licensing and trademark page (meshtastic.org; exact URL not recorded) | 2026-12-19 | (Lawra) `meshtastic` is GPL-3.0-only; its marks may not appear in third-party product names (D7) | Current |
| Raspberry Pi trademark rules (raspberrypi.com; exact URL not recorded) | 2026-12-19 | (Lawra) The required "Raspberry Pi is a trademark of Raspberry Pi Ltd." sentence | Current |
| [PEP 495](https://peps.python.org/pep-0495/), "Temporal Arithmetic" and "Methods" | 2026-12-25 | (Snakey) timedelta arithmetic returns `fold=0`; `replace()` copies `fold`; why D8.6 already held and why `fold=0` is now explicit | Current |
| [meshtastic/protobufs mesh.proto](https://raw.githubusercontent.com/meshtastic/protobufs/master/meshtastic/mesh.proto), [firmware NodeDB.cpp](https://raw.githubusercontent.com/meshtastic/firmware/master/src/mesh/NodeDB.cpp) | 2026-12-25 | (Snakey) Node numbers 0-3 are reserved (`NUM_RESERVED 4`), so `if node is None` vs `if not node` in `check_radios.py` is equivalent for real radios | Current |
| `pip-audit` 2.10.1 on WSL Debian 13 (run by Linny) | 2026-12-25 | `-r requirements-installed.txt --no-deps --disable-pip` works through `pipx run`; Debian's venv pip 25.1.1 has six advisories (D8.16) | Current |
| Root venv package metadata (`Lib/site-packages`) | 2026-12-19 | (Lawra) Every dependency's licence; all fit GPL-3.0 (list in the standardize plan, Part A) | Superseded: the root venv was deleted 2026-12-25 (D8.13); use `.venv` |
