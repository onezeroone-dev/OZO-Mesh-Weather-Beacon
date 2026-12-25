# Security policy

## Supported versions
Only the latest release gets security fixes.

## Reporting a vulnerability
Please report security problems privately, not in a public issue:

- **Preferred:** use GitHub's private vulnerability reporting: on this repository's **Security** tab, select **Report a vulnerability**.
- **Or by email:** alievertz@onezeroone.dev.

Say which release you used, what you found and how to reproduce it. This is a one-person project maintained in spare time: reports are read and answered as soon as possible, but there's no guaranteed response time, and fixes come with no warranty (see [License](README.md#license)).

## Setting it up safely
- **Configuration and the API key:** keep `/etc/ozo-meshtastic-tw/config.json` owned by `root`, group `ozo-meshtastic`, mode `0640`, as the installer creates it. It may hold the optional NOAA `api_key`; don't make it readable by other users or commit your own `config.json` anywhere.
- **The service user:** run the service only as the unprivileged `ozo-meshtastic` user from the supplied unit. Don't run it as `root`, and don't add that user to groups it doesn't need.
- **Serial access:** `dialout` gives every member access to every serial device on the system, not just the radio. Add only the service user (and your own account, if you run the checks by hand) to it.
- **Network:** the service listens on no ports. It makes outbound HTTPS requests to `api.weather.gov` and connects to gpsd (and `meshtasticd` in TCP mode). gpsd on Debian listens only on `localhost` by default; keep it that way. `meshtasticd`'s API on port 4403 is different: it listens on every IPv4 address, with no authentication and no setting to change that, so anyone who can reach the Pi on that port can read the radio's channel keys, change its settings or send messages as it. If you use TCP mode, block port 4403 from other machines with a firewall (allow it only from `localhost`).
- **Updates:** the installer downloads the newest versions of the Python dependencies from PyPI when it runs, as `root`. Re-run it to pick up security fixes in them, and check the service afterwards.
- **Checking the installed versions:** after each run, the installer lists the exact versions it installed in `/opt/ozo-meshtastic-tw/requirements-installed.txt` (and, when they changed, the previous list in `requirements-installed.txt.previous`). To check them for known vulnerabilities, run [pip-audit](https://pypi.org/project/pip-audit/) as your normal user, not `root` (on Debian, `sudo apt install pipx` first): `pipx run pip-audit --no-deps --disable-pip -r /opt/ozo-meshtastic-tw/requirements-installed.txt`. It exits 0 when it finds nothing and 1 when it finds something; re-run the installer to pick up fixed versions of the dependencies. The list includes `pip` itself, which comes from the system's packages (`python3-pip-whl`, through `python3-venv`) and isn't upgraded by the installer.

See [Security notes](README.md#security-notes) and [Install as a service](README.md#install-as-a-service).
