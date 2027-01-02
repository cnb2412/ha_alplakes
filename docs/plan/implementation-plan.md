# Implementation Plan: HA Alplakes

Status: Draft | Version: 0.3 | Date: 2027-01-01
Based on: Spec 0.6, Architecture 0.4

Legend: [ ] open · [~] in progress · [x] done · [-] dropped

Steps are sized for about one hour of review by the owner. Steps tagged [manual] can only be done by the owner; each comes right before the step that needs it and says exactly what to provide. Code steps that introduce new technology (config flow, subentries, coordinator) follow the owner-paced approach: explanation first, then the owner types.

## Milestone 1: Live on the owner's instance
Releasable state: version 0.1.0, installed through HACS as a custom repository on the owner's Home Assistant. All use cases work and the fair-use limits hold. All basins are shown by a readable form of their identifier; English basin names follow in Milestone 2.

### [x] STEP-01: Walking skeleton (local)
- **Goal:** Prove the toolchain end to end with an integration that loads and does nothing.
- **Covers:** ADR-007, NFR-001 (partly)
- **Depends on:** —
- **Done when:** `uv sync`, `uv run pytest` (one trivial test that sets up the integration), `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy custom_components` all pass locally; `custom_components/alplakes/` contains `manifest.json` (domain, version, empty `requirements`, `config_flow: true`) and the repository root contains `hacs.json` with minimum Home Assistant version 2026.10.0.
- **Notes:** New technology for the owner: uv, `pyproject.toml`, the Home Assistant integration layout and `pytest-homeassistant-custom-component`.

### [x] MANUAL-01 [manual]: Repository metadata for HACS validation
- **Goal:** Give the repository the metadata that `hacs/action` checks.
- **Covers:** NFR-001
- **Depends on:** —
- **Owner provides:** In tf_github_iac, set the repository description (e.g. "Home Assistant integration for Alplakes lake water temperatures") and topics (at least `home-assistant`, `hacs`, `integration`) for `cnb2412/ha_alplakes`, set its visibility to public (NFR-001), apply the changes, and make sure GitHub Actions is enabled. Tell Claude when it is done.

### [x] STEP-02: CI and release check
- **Goal:** Check every push and pull request automatically against NFR-001 and the definition of done.
- **Covers:** ADR-007, NFR-001
- **Depends on:** STEP-01, MANUAL-01
- **Done when:** Workflow *validate* (`home-assistant/actions/hassfest`, `hacs/action` with category `integration`; on push, pull request and a daily schedule) and workflow *ci* (ruff, mypy, pytest) are green on the pull request; a release workflow fails if the tag `vX.Y.Z` does not match the version in `manifest.json`; Dependabot is configured for GitHub Actions and Python dependencies.
- **Notes:** HACS checks that need the brands repository may have to be ignored until STEP-13. Required status checks are set by the owner through infrastructure as code, not here.

### [x] STEP-03: Alplakes client
- **Goal:** Retrieve the basin list and the top-layer model series reliably, with fair-use behavior built in.
- **Covers:** ADR-003, FR-012 (research variants filtered), FR-004 (data), NFR-005
- **Depends on:** STEP-01
- **Done when:** Unit tests with responses recorded from the live API pass for: basin list without `_python_enkf` variants; series request with depth 0 and a window from 6 h before now to an open end; the four error kinds (unreachable, rate-limited, basin unknown, invalid data, including a unit other than °C); every request carries a User-Agent with name, version and repository URL (test references NFR-005); every request has a timeout.

### [x] STEP-14: Pre-commit hooks and secret scanning
- **Goal:** Stop passwords, tokens and private keys before they are committed to the public repository, and catch lint and type errors early.
- **Covers:** ADR-008, ADR-007
- **Depends on:** STEP-02
- **Done when:**
  - `.pre-commit-config.yaml` contains Betterleaks; private key, merge conflict, large file, JSON/YAML/TOML syntax, trailing whitespace and end-of-file checks; and ruff check, ruff format check and mypy through `uv run`.
  - `uv run pre-commit run --all-files` passes, and a full-history Betterleaks scan reports no findings.
  - In a throwaway repository outside the project, a commit with a generated fake token and one with a fake private key are both rejected.
  - Workflow *ci* scans the git history with Betterleaks and is green on the pull request.
  - Dependabot keeps the hook versions current, if it supports the `pre-commit` ecosystem.
  - "Development & tooling" in `architecture.md` lists the commands to install and run the hooks.
- **Notes:** New technology: pre-commit, Betterleaks. The Betterleaks hook scans staged changes only, so `pre-commit run --all-files` does not replace the history scan; CI needs a checkout with full history. Pin hooks and the CI scanner to the same fixed version, and GitHub Actions to a commit SHA. Exclude `tests/fixtures/` (recorded responses) from hooks that change files. Allow false positives individually, never by disabling a rule globally. Never commit the fake secrets.

### [x] STEP-04: UC-001 main, A1, A2, E1 – add a basin
- **Goal:** The lake swimmer can add the integration with a first basin, and further basins, through the UI.
- **Covers:** UC-001 (main, A1, A2, E1), FR-001, FR-003, FR-011, FR-012 (readable identifier), FR-015, ADR-001
- **Depends on:** STEP-03
- **Done when:** Tests for UC-001-AC1, UC-001-AC3, UC-001-AC5, UC-001-AC6, UC-001-AC7 and UC-001-AC8 pass; DoD from CLAUDE.md met.
- **Notes:** New technology: config flow and config subentry flow. The sensor exists but stays unavailable; retrieval follows in STEP-06.

### [x] STEP-05: UC-001 E2 – reject duplicates
- **Goal:** A basin can't be configured twice, and there is only one Alplakes config entry.
- **Covers:** UC-001 (E2), FR-006, ADR-001
- **Depends on:** STEP-04
- **Done when:** Tests for UC-001-AC9 and for the single-entry guard pass; DoD met.

### [x] STEP-06: UC-002 main and A2 – show the current water temperature
- **Goal:** Each basin is retrieved every 3 h, and its sensor shows the current value, the time of the last successful retrieval and the attribution.
- **Covers:** UC-002 (main, A2), UC-003 (main), FR-004, FR-005, FR-009, FR-010, NFR-008, ADR-002, ADR-005, ADR-006
- **Depends on:** STEP-04
- **Done when:** Tests for UC-002-AC1, UC-002-AC2, UC-002-AC3, UC-002-AC6, UC-003-AC1 and UC-003-AC2 pass; a test checks the 3-hour interval (NFR-008); DoD met.
- **Notes:** New technology: `DataUpdateCoordinator`, entity registry, `unique_id`. The value selection is a pure function.

### [x] STEP-07: Request cap and pause after HTTP 429
- **Goal:** No basin ever gets more requests than the fair-use limits allow, including across entry reloads.
- **Covers:** NFR-003, UC-002 (A2), UC-005 (A1), ADR-005
- **Depends on:** STEP-06
- **Done when:** Tests with frozen time for UC-002-AC5 and UC-005-AC3 pass, including a case with repeated entry reloads; DoD met.

### [x] STEP-08: UC-002 A1 – advance to the next time step
- **Goal:** The sensor value follows the 3-hour time steps of the series without a new retrieval.
- **Covers:** UC-002 (A1), FR-004, ADR-006
- **Depends on:** STEP-06
- **Done when:** Test for UC-002-AC4 passes with time travel; DoD met.

### [x] STEP-09: UC-005 and UC-002 E1 – bridge an Alplakes outage
- **Goal:** After failed retrievals the sensor keeps showing values from the last series for 48 h, then becomes unavailable; after a restart it waits for the first success.
- **Covers:** UC-005 (main, A2, E1, E2), UC-002 (E1), UC-003 (E1), FR-008, FR-015, ADR-006
- **Depends on:** STEP-08
- **Done when:** Tests for UC-002-AC7, UC-005-AC1, UC-005-AC2, UC-005-AC4, UC-005-AC5, UC-005-AC6 and UC-003-AC4 pass; DoD met.
- **Notes:** Decisions made by Claude on the owner's behalf: (1) the last series of each basin is kept in memory at integration level, like the request history, so an entry reload does not end the bridging; (2) the series is dropped when its basin or the integration is removed, so a basin that is added again starts unavailable (FR-015); (3) at exactly 48 h the sensor is already unavailable ("once 48 hours have passed", FR-008).

### [x] STEP-10: UC-004 – remove a basin
- **Goal:** Removing a basin removes its sensor and ends all requests for it, without affecting other basins.
- **Covers:** UC-004 (main, A1, E1, E2), FR-007, FR-014, ADR-001, ADR-005
- **Depends on:** STEP-06
- **Done when:** Tests for UC-004-AC1 to UC-004-AC6 pass; DoD met.
- **Notes:** Needed no new production code: Home Assistant removes the sensor and the device together with the subentry, and the entry reload from STEP-04 ends the requests. Decision made by Claude on the owner's behalf: the brief unavailability of the other sensors (see "Discovered work") is accepted for now, because it follows from ADR-001.

### [x] STEP-11: Prepare release 0.1.0
- **Goal:** A documented, versioned state ready for the owner to release.
- **Covers:** NFR-007
- **Depends on:** STEP-02, STEP-05, STEP-07, STEP-09, STEP-10
- **Done when:** `README.md` covers installation through HACS as a custom repository, adding and removing basins, and states (1) values are simulated, not measured, (2) accuracy varies by lake, with a link to the Alplakes accuracy view, (3) the attribution; version in `manifest.json` is 0.1.0; CI is green on main.
- **Notes:** Decisions made by Claude on the owner's behalf: (1) the README describes both ways to install, because HACS is built into Home Assistant as the Marketplace since 2026.11 and the minimum version is 2026.10.0; (2) the accuracy link is https://www.alplakes.eawag.ch/performance, which shows the error (RMSE) per lake and model; (3) a test checks the three statements of NFR-007.

### [ ] MANUAL-02 [manual]: Release 0.1.0 and go live
- **Goal:** Milestone 1 runs on the owner's instance.
- **Covers:** G-03 (start of the season run)
- **Depends on:** STEP-11
- **Owner provides:** Create the GitHub release with tag `v0.1.0` and confirm the release workflow is green. On your Home Assistant, add `https://github.com/cnb2412/ha_alplakes` as a HACS custom repository (type Integration; on Home Assistant 2026.11 or newer: **Settings > Marketplace > Add from link**), install it, restart, add one basin, and report to Claude the sensor state and attributes after the first retrieval, plus any log warnings.

## Milestone 2: HACS default store
Releasable state: version 0.2.0 with English basin names, submitted to the HACS default store.

### [x] STEP-12: Basin names data file
- **Goal:** Known basins are shown with their English name.
- **Covers:** UC-001 (main, AC2 names part), UC-003 (A1), FR-012, ADR-004
- **Depends on:** STEP-04
- **Done when:** The data file is generated once from the English names of the Alplakes website list plus hand-written names for the 12 split basins; tests for UC-001-AC2 and UC-003-AC3 and a format and uniqueness test pass; DoD met.
- **Notes:** The data file is a dictionary in `basin_names.py` with names for all 132 basins offered on 2027-01-02. Decision made by the owner: a stored title is replaced by the basin name at setup only if it still is the readable identifier, so titles chosen by the user stay. If a basin name is corrected later, only the device name follows, not the stored title.

### [ ] STEP-13: Store readiness and release 0.2.0
- **Goal:** The repository meets the current HACS default store requirements.
- **Covers:** NFR-001, G-04
- **Depends on:** STEP-12
- **Done when:** Current HACS default and brands requirements are checked and documented in the step notes; brand image and texts added as required; `hacs/action` passes without ignored checks; version 0.2.0; CI green.

### [ ] MANUAL-03 [manual]: Setup timing, release 0.2.0 and store submission
- **Goal:** Prove NFR-002 and submit to the HACS default store.
- **Covers:** NFR-002, UC-001-AC4, G-04
- **Depends on:** STEP-13
- **Owner provides:** On a fresh Home Assistant instance, time the setup from "HACS installed" to "one basin added" (target under 5 minutes) and report the time. Create the GitHub release `v0.2.0`. From your own GitHub account, open the pull request to `hacs/default` (and to the brands repository if STEP-13 found it necessary).

## Milestone 3: Season proof

### [ ] MANUAL-04 [manual]: Season availability
- **Goal:** Confirm that the integration ran a full season.
- **Covers:** NFR-006, UC-005-AC7, G-03
- **Depends on:** MANUAL-02
- **Owner provides:** After the season May–September 2027, export or report the availability of one water temperature sensor from the Home Assistant history, together with known Alplakes outages, so the share of time available (target ≥ 99 % excluding Alplakes outages) can be computed.

## Coverage
| ID | Step(s) |
|----|---------|
| FR-001 | STEP-04 |
| FR-003 | STEP-04 |
| FR-004 | STEP-03, STEP-06, STEP-08 |
| FR-005 | STEP-06 |
| FR-006 | STEP-05 |
| FR-007 | STEP-10 |
| FR-008 | STEP-09 |
| FR-009 | STEP-06 |
| FR-010 | STEP-06 |
| FR-011 | STEP-04 |
| FR-012 | STEP-03, STEP-04, STEP-12 |
| FR-014 | STEP-10 |
| FR-015 | STEP-04, STEP-09 |
| UC-001-AC1 | STEP-04 |
| UC-001-AC2 | STEP-04 (no research variants), STEP-12 (names) |
| UC-001-AC3 | STEP-04 |
| UC-001-AC4 | MANUAL-03 |
| UC-001-AC5 | STEP-04 |
| UC-001-AC6 | STEP-04 |
| UC-001-AC7 | STEP-04 |
| UC-001-AC8 | STEP-04 |
| UC-001-AC9 | STEP-05 |
| UC-002-AC1 | STEP-06 |
| UC-002-AC2 | STEP-06 |
| UC-002-AC3 | STEP-06 |
| UC-002-AC4 | STEP-08 |
| UC-002-AC5 | STEP-07 |
| UC-002-AC6 | STEP-06 |
| UC-002-AC7 | STEP-09 |
| UC-003-AC1 | STEP-06 |
| UC-003-AC2 | STEP-06 |
| UC-003-AC3 | STEP-12 |
| UC-003-AC4 | STEP-09 |
| UC-004-AC1 | STEP-10 |
| UC-004-AC2 | STEP-10 |
| UC-004-AC3 | STEP-10 |
| UC-004-AC4 | STEP-10 |
| UC-004-AC5 | STEP-10 |
| UC-004-AC6 | STEP-10 |
| UC-005-AC1 | STEP-09 |
| UC-005-AC2 | STEP-09 |
| UC-005-AC3 | STEP-07 |
| UC-005-AC4 | STEP-09 |
| UC-005-AC5 | STEP-09 |
| UC-005-AC6 | STEP-09 |
| UC-005-AC7 | MANUAL-04 |
| NFR-001 | STEP-01, STEP-02, STEP-13 |
| NFR-002 | MANUAL-03 |
| NFR-003 | STEP-07 |
| NFR-005 | STEP-03 |
| NFR-006 | MANUAL-04 |
| NFR-007 | STEP-11 |
| NFR-008 | STEP-06 |

FR-002, FR-013 and NFR-004 are deprecated and not planned.

## Discovered work
- STEP-01: `constraint-dependencies` in `pyproject.toml` copies two pins from Home Assistant's `package_constraints.txt`. They must be updated by hand together with `pytest-homeassistant-custom-component`; Dependabot pull requests for that package (STEP-02) may fail until then.
- STEP-01: hassfest may require translation files because `config_flow` is `true`, although the flow steps only follow in STEP-04. Check in STEP-02. Result: hassfest passes without them.
- MANUAL-01: the repository only allows GitHub Actions pinned to a full commit SHA. The workflows in STEP-02 must pin every action that way, including `hacs/action` and `home-assistant/actions/hassfest`.
- STEP-02: STEP-13 must remove `ignore: brands` from `.github/workflows/validate.yml`.
- STEP-02: `hacs/action` warns that `manifest.json` has no categories (https://contributors.home-assistant.io/core/integrations/categories/). It is not an error today; decide by STEP-13.
- STEP-02: Dependabot reports 47 open alerts for `pillow` and `orjson`. Both are only in the development environment, and Home Assistant determines their versions; check whether a newer `pytest-homeassistant-custom-component` resolves them.
- STEP-02: SHA pinning covers the action definitions only. hassfest and `hacs/action` still pull the newest container image on every run.
- STEP-03: Alplakes answers with HTTP 400 for an unknown basin, not 404 as ADR-003 assumes, and also with HTTP 400 for a period without data. The client tells them apart by the message text; if that text changes, an unknown basin is reported as invalid data, which is still a failed retrieval.
- STEP-03: ADR-003 does not cover other unexpected HTTP statuses (e.g. 403, 422). The client reports them as invalid data.
- STEP-03: the basin list took 9 s to load (about 200 KB, one measurement on 2026-12-27). STEP-04 should consider this wait in the config flow; the request timeout is 30 s.
- STEP-14: in `/workspace` (virtiofs mount), `git ls-files` sometimes returned nothing with exit code 0, so `pre-commit run --all-files` reported success without checking any file. It did not happen in a clone on ext4; the cause is not confirmed. Both Betterleaks hooks use `always_run` for this reason. If all other hooks show "no files to check", run them again.
- STEP-14: the general hooks (private keys, file syntax, whitespace) run locally only; CI runs the secret scan, ruff, mypy and pytest.
- STEP-04: Home Assistant stores the subentry title when a basin is added. Basins added before STEP-12 therefore keep the readable identifier as their title in the integration page, while the device name follows the data file. STEP-12 must decide whether to update existing titles. Result: STEP-12 updates titles that still are the readable identifier.
- STEP-04: on the same virtiofs mount, `git diff` also sometimes returned nothing despite changes. `pre-commit run --all-files` then reports "files were modified by this hook" for hooks that change nothing. All hooks passed in a copy on a local file system.
- STEP-04: NFR-003 forbids another request within 1 hour after an HTTP 429, but FR-011 and UC-001 E1 let the user try again in the dialog, also after a 429. The dialog sends the basin list request again at once. Result: spec v0.6 exempts the basin list from NFR-003; STEP-07 limits model series requests only.
- STEP-07: ADR-005 states that the 3-hour interval alone keeps the 1-hour pause after an HTTP 429. That does not hold for an entry reload, which retrieves at once. The request cap therefore also keeps the pause; the decision in ADR-005 is unchanged.
- STEP-07: an entry reload (basin added or removed) discards the retrieved model series. If the retrieval after the reload fails or is refused by the request cap, all sensors are unavailable until the next successful retrieval, although FR-008 requires 48 h of bridging. STEP-09 must keep the series across reloads, but not across Home Assistant restarts (FR-015). Result: done in STEP-09.
- STEP-07: a basin added within 1 hour after an HTTP 429 shows its first value only after about 3 h, because its first request is refused and the next one follows at the regular interval. NFR-003 would allow that first request.
- STEP-10: adding or removing a basin reloads the entry (ADR-001), so the sensors of all other basins are unavailable for a moment before they show their value again. An automation with a numeric threshold (UC-003) may trigger again because of this. Decide whether UC-004-AC3 allows it; avoiding it needs a new ADR, because ADR-001 requires the reload.
- STEP-11: since Home Assistant 2026.11, HACS is built in as the Marketplace (https://hacs.xyz/docs/marketplace/). `hacs/default`, `hacs.json` and the HACS action stay in use. The spec (NFR-001, NFR-002), ADR-007 and STEP-13 only mention HACS; check the wording and the Marketplace publishing rules before STEP-13.
- STEP-12: ADR-004 speaks of 12 split basins without an entry in the website list. Only 10 of them are split basins. `aegeri` is listed there under the key `ageri`, and `steinsee` is a lake of its own that is missing from the list. The decision in ADR-004 is unchanged.

## Changelog
| Version | Date | Change |
|---------|------|--------|
| 0.1 | 2026-12-25 | Initial plan |
| 0.2 | 2027-01-01 | Added STEP-14 (pre-commit hooks and secret scanning, ADR-008), to be done before STEP-04 |
| 0.3 | 2027-01-01 | Updated to spec v0.6: STEP-07 does not limit requests for the basin list (NFR-003) |
