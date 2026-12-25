# ADR-003: Own Alplakes client module using the Home Assistant HTTP session

Status: Proposed | Date: 2026-12-25

## Context
The integration needs two things from the Alplakes API: the list of 1D basins (FR-012, FR-011) and the model series of the top layer for one basin (FR-004). No Alplakes client library exists on PyPI. Home Assistant guidelines prefer API code outside the integration, but small integrations, including the reference integration, keep a small API module inside it. Every request must carry a descriptive User-Agent (NFR-005). The API sends no caching or rate-limit headers.

## Decision drivers
- FR-004, FR-011, FR-012: basin list and current model series.
- NFR-005: User-Agent with name, version and repository URL on every request.
- NFR-003: request only what is needed; handle 429.
- Constraint NFR-001: passes hassfest and HACS validation.
- Best-effort maintenance (brief): few moving parts and no extra release process.

## Considered options
1. Own small client module inside the integration, using the Home Assistant client session.
2. Separate Python library published on PyPI.
3. Use other endpoints (depth-time series or file downloads) instead of the point endpoint.

## Decision
We use option 1. The module wraps `async_get_clientsession` and offers two calls:
- `GET /simulations/1d/metadata` for the basin list; research variants (`_python_enkf`) are filtered out (FR-012).
- `GET /simulations/1d/point/simstrat/{basin}/{start}/{end}/0`: depth 0 snaps to the top layer. The window starts 6 h before now and ends far in the future, so one request returns the whole forecast (about 40 three-hour time steps, about 2 KB).

The User-Agent is built in one place from the manifest version and the repository URL. Every request has a timeout. The client maps all failures to four error kinds: unreachable (network, timeout, 5xx), rate-limited (429), basin unknown (404 or basin missing), and invalid data (unexpected shape or unit). It also enforces the per-basin request cap from ADR-005.

## Consequences
- **Positive:** No extra package or release process; `requirements` in the manifest stays empty. The client is small and is tested with recorded responses.
- **Negative:** The client is tied to the integration and can't be reused by others. The undocumented response shape is checked only by our own tests; an API change shows up as "invalid data".
- **Follow-ups:** Client module, error types, User-Agent test (NFR-005), fixtures recorded from the live API.

## Rejected options
**Separate PyPI library** is the Home Assistant guideline for Core integrations (NG-01 says this is not Core). It doubles the release work for a two-call API.

**Depth-time series or file endpoints** return much more data than needed and add parsing, against the fair-use rules behind NFR-003.

## Sources
- [Alplakes API documentation](https://alplakes-api.eawag.ch/docs)
- [Reference integration prusuino/ha_swiss_avalanche_bulletin](https://github.com/prusuino/ha_swiss_avalanche_bulletin)
- [PyPI: no package "alplakes"](https://pypi.org/pypi/alplakes/json)
