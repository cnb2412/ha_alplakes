# Architecture: HA Alplakes

Status: Draft | Version: 0.6 | Date: 2027-01-02 | Spec version: 0.6

## 1. Context and scope
HA Alplakes is a Home Assistant custom integration, installed through HACS. It runs inside the user's Home Assistant instance and talks to one external system, the Alplakes API. There is no backend, and the integration stores no data outside Home Assistant.

```mermaid
flowchart LR
  user([Lake swimmer / automation tinkerer])
  subgraph ha[Home Assistant instance]
    integ[HA Alplakes integration]
  end
  api[(Alplakes API<br/>alplakes-api.eawag.ch)]
  hacs[(HACS / GitHub releases)]
  user -- UI: add/remove basins,<br/>dashboards, automations --> ha
  integ -- HTTPS GET, own User-Agent --> api
  hacs -- install / update --> ha
```

## 2. Solution overview
- One config entry "Alplakes", with each configured basin as a config subentry and its own device ([ADR-001](adr/ADR-001-configuration-model.md)).
- The sensor's `unique_id` and the device are derived from the Alplakes basin identifier ([ADR-002](adr/ADR-002-sensor-identity.md)).
- A small client module inside the integration calls two Alplakes endpoints through the Home Assistant HTTP session ([ADR-003](adr/ADR-003-alplakes-client.md)).
- Basin names come from a data file in the integration ([ADR-004](adr/ADR-004-basin-names.md)).
- One coordinator per basin retrieves the model series every 3 h. A request cap enforces the fair-use limits ([ADR-005](adr/ADR-005-polling-and-retries.md)).
- The sensor computes the current value from the in-memory series and handles the 48-hour outage window itself ([ADR-006](adr/ADR-006-outage-bridging.md)).
- Python 3.14, ruff, mypy, pytest; CI runs hassfest, HACS validation and the tests; releases are manual GitHub releases ([ADR-007](adr/ADR-007-tooling-ci-release.md)).
- Pre-commit hooks scan for secrets and run ruff and mypy; CI also scans the Git history for secrets ([ADR-008](adr/ADR-008-pre-commit-secret-scanning.md)).

## 3. Building blocks

```mermaid
flowchart TB
  subgraph integ[custom_components/alplakes]
    init[Setup / unload]
    flow[Config flow + basin subentry flow]
    names[Basin names data file]
    client[Alplakes client]
    cap[Request cap<br/>integration level]
    coord[Basin coordinator<br/>one per basin]
    sensor[Water temperature sensor<br/>one per basin]
  end
  api[(Alplakes API)]
  flow --> client
  flow --> names
  init --> coord
  coord --> client
  client --> cap
  client --> api
  sensor --> coord
  sensor --> names
```

| Component | Responsibility | Implements | ADRs |
|-----------|----------------|------------|------|
| Setup / unload | Sets up one coordinator and sensor per subentry. Reloads the entry when a subentry is added or removed, and stops the coordinators on unload. Replaces a stored basin title that still is the readable identifier by the basin name. | FR-006, FR-007, FR-012, FR-014, UC-001, UC-004 | ADR-001, ADR-005 |
| Config flow and basin subentry flow | Creates the single entry together with the first basin, then adds further basins. Lists the basins without research variants and with their names. Rejects duplicates. Shows an error and creates nothing when Alplakes is unreachable. | FR-001, FR-006, FR-011, FR-012, UC-001 | ADR-001, ADR-004 |
| Basin names data file | Maps a basin identifier to its English name, with a readable fallback for unknown basins. | FR-012 | ADR-004 |
| Alplakes client | Two calls: the basin list (`1d/metadata`) and the top-layer series (`1d/point`, depth 0, window from 6 h ago to an open end). Sets the User-Agent and a timeout, and maps failures to four error kinds: unreachable, rate-limited, basin unknown, invalid data. Asks the request cap before each series request; a refused request is a failure of its own kind. | FR-004, FR-008, FR-011, FR-012, NFR-005 | ADR-003 |
| Request cap | Records each basin's request times in a sliding 24-hour window and refuses a 25th request. Refuses series requests for all basins within 1 hour after a series request was answered with HTTP 429. Lives at integration level, so it survives entry reloads, which retrieve at once. | NFR-003 | ADR-005 |
| Basin coordinator | Retrieves the series every 3 h and raises `UpdateFailed` on failure. Keeps the last good series and the time of the last success in memory only. They are held at integration level, so they survive entry reloads, and are dropped when the basin is removed. | NFR-008, FR-008, FR-015, UC-005 | ADR-005, ADR-006 |
| Water temperature sensor | Shows the value (°C) of the latest time step not later than now. Available only if a series exists and the last success is less than 48 h ago. A timer fires at the next time step or at the 48-hour limit. Attributes: last successful retrieval, attribution. Stable `unique_id`. | FR-003, FR-004, FR-005, FR-008, FR-009, FR-010, FR-015, UC-002, UC-003, UC-005 | ADR-002, ADR-006 |
| User documentation (README) | States that the values are simulated, that accuracy varies (with a link to Alplakes), and the attribution. | NFR-007 | — |

FR-002, FR-013 and NFR-004 are deprecated and are not implemented.

## 4. Runtime view

### Add a basin (UC-001)
```mermaid
sequenceDiagram
  actor U as Lake swimmer
  participant F as Config / subentry flow
  participant C as Alplakes client
  participant A as Alplakes API
  participant HA as Home Assistant
  U->>F: Start "add basin"
  F->>C: list basins
  C->>A: GET /simulations/1d/metadata
  alt unreachable / 429 / invalid
    A-->>C: error
    F-->>U: "Alplakes is unreachable", nothing created (FR-011)
  else ok
    A-->>C: basins
    F-->>U: basins without research variants, with names (FR-012)
    U->>F: select basin
    alt already configured
      F-->>U: reject duplicate (FR-006)
    else new
      F->>HA: create entry + subentry, or only subentry
      HA->>HA: reload entry, create coordinator and sensor (unavailable, FR-015)
    end
  end
```

### Regular retrieval and outage bridging (UC-002, UC-005)
```mermaid
sequenceDiagram
  participant T as Every 3 h
  participant K as Basin coordinator
  participant C as Alplakes client
  participant A as Alplakes API
  participant S as Sensor
  T->>K: refresh
  K->>C: series(basin)
  C->>C: check request cap (NFR-003)
  C->>A: GET /simulations/1d/point/simstrat/{basin}/{start}/{end}/0
  alt success
    A-->>C: time steps + T (degC)
    K->>K: store series, last success = now
  else failure (unreachable, 429, unknown basin, invalid data, cap)
    K->>K: keep old series, raise UpdateFailed
  end
  K-->>S: notify
  S->>S: available = series exists and now - last success < 48 h
  S->>S: value = latest time step not later than now
  S->>S: timer at min(next time step, last success + 48 h)
```

## 5. Deployment
There is no hosting. Users install the integration through HACS from the public GitHub repository `cnb2412/ha_alplakes`. A release is a GitHub release with tag `vX.Y.Z`. CI checks that the tag matches the version in `manifest.json`, and HACS offers the release as an update. The minimum Home Assistant version is set in `hacs.json` (ADR-007). The owner's own instance is the first production user.

## 6. Crosscutting concepts
- **Personal data:** none. Requests contain only basin identifiers, time ranges and the User-Agent.
- **Secrets:** none; the Alplakes API needs no key. Secret scanning before each commit and in CI keeps accidental secrets out of the public repository (ADR-008).
- **Error handling:** the client maps all Alplakes failures to four error kinds and reports requests refused by the request cap as a fifth. The coordinator turns them into `UpdateFailed`, and the sensor bridges them for 48 h (ADR-006). The config flow shows them as "Alplakes is unreachable" (FR-011).
- **Logging:** standard coordinator logging of failed updates. No values or extra data are logged.
- **Fair use:** User-Agent on every request (NFR-005); 3-hour interval plus request cap for model series; basin list requests are exempt (NFR-003).
- **Licensing:** the attribution "Data: Alplakes, Eawag (CC BY 4.0)" is a sensor attribute (FR-010) and appears in the README (NFR-007).
- **Persistence:** none beyond Home Assistant's own config entries and entity registry (FR-015).

## 7. NFR mapping
| NFR | How it is met | Where | Verified by |
|-----|---------------|-------|-------------|
| NFR-001 | Repository layout and manifest follow HACS and Home Assistant rules. | Repository root, `manifest.json`, `hacs.json` | CI workflow *validate* (hassfest, `hacs/action`) |
| NFR-002 | Basin picked from a list in one flow; no YAML. | Config flow | Manual test on a fresh instance (UC-001-AC4) |
| NFR-003 | 3-hour interval; per-basin cap of 24 in a sliding 24 h; no series request for any basin within 1 h after a 429, also across entry reloads. Requests for the basin list are not counted. The history starts empty with Home Assistant, so the first request after a start ignores earlier ones. | Coordinator, request cap | Unit tests with frozen time |
| NFR-005 | User-Agent built in one place from name, manifest version and repository URL. | Alplakes client | Unit test checking every request |
| NFR-006 | Independent coordinators; failures bridged for 48 h from the cached series. | Coordinator, sensor | Tests for UC-005; season run on the owner's instance |
| NFR-007 | README section on simulated values, accuracy link and attribution. | `README.md` | Review checklist before release |
| NFR-008 | Update interval of 3 h, below the 6 h limit. | Coordinator | Unit test on the interval |

## 8. Risks and technical debt
- **Undocumented API details:** the response shape and the website name list are not formally documented. An API change shows up as "invalid data" and, after 48 h, as an unavailable sensor. Mitigation: tests with recorded responses and the Alplakes mailing list.
- **No availability guarantee from Alplakes:** NFR-006 excludes Alplakes downtime, but long outages still show as unavailable sensors.
- **Tested against one Home Assistant version:** versions between the minimum and the current release are not tested (ADR-007).
- **Subentries are relatively new:** few examples exist, and Home Assistant may change the API. Revisit ADR-001 if subentry deprecations appear.
- **Restarts:** the request history starts over with every Home Assistant start (spec v0.5, NFR-003).

## 9. Development & tooling
- Runtime and package manager: Python 3.14, `uv` (ADR-007)
- Install: `uv sync`
- Dev server: none; manual test in a local Home Assistant instance with the integration copied or mounted into `custom_components/`
- Build: none (the integration is pure Python; HACS installs from the GitHub release)
- Test: `uv run pytest`
- Lint: `uv run ruff check . && uv run ruff format --check .`
- Typecheck: `uv run mypy custom_components`
- Git hooks: `uv run pre-commit install` once per clone; run all hooks with `uv run pre-commit run --all-files` (ADR-008)
- Secret scan of the Git history: `uv run pre-commit run betterleaks-history --hook-stage manual --all-files`
- Validation: CI workflow *validate* (hassfest, `hacs/action`)
- Source code: `custom_components/alplakes/`, tests: `tests/`

## 10. Changelog
| Version | Date | Change |
|---------|------|--------|
| 0.1 | 2026-12-25 | Initial draft |
| 0.2 | 2027-01-01 | Added pre-commit hooks and secret scanning (ADR-008) |
| 0.3 | 2027-01-01 | Requests for the basin list are exempt from NFR-003 (spec v0.6) |
| 0.4 | 2027-01-01 | The request cap also keeps the 1-hour pause after HTTP 429, because an entry reload retrieves at once (STEP-07) |
| 0.5 | 2027-01-01 | The last series of a basin survives entry reloads, so that they do not end the bridging (FR-008, STEP-09) |
| 0.6 | 2027-01-02 | The setup gives basins added before they had a name their basin name as title (FR-012, STEP-12) |
