# History

Finished text moved out of `STATUS.md`, word for word. Newest first.

## Moved on 2026-12-26 (handoff after the pre-release security review)

### 2026-12-26: threat model agreed, trademark lines done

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
