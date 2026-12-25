# ADR-005: One coordinator per basin, 3-hour interval, hard request cap

Status: Accepted | Date: 2026-12-25

## Context
Each basin must be retrieved at least every 6 h (NFR-008), at most 24 times in any 24 h, and not within 1 h after a 429 (NFR-003). No requests may follow a removed basin (FR-014), and basins should not affect each other (ADR-001). Alplakes sends no `Retry-After` or rate-limit headers. Two effects add requests outside the regular interval: every Home Assistant start retrieves right away (FR-015 forbids keeping data across restarts), and adding or removing a basin reloads the whole entry (ADR-001).

## Decision drivers
- NFR-003: at most 24 requests per basin in any 24 h; none within 1 h after a 429 (not counting the first request after a Home Assistant start).
- NFR-008: each basin retrieved at least every 6 h.
- FR-006, FR-014: independent basins; no requests after removal.
- NFR-006: availability, with outage bridging per ADR-006.
- ADR-001, ADR-003.

## Considered options
1. One coordinator per basin with a fixed 3-hour interval; failures retried at the next regular tick; plus a hard per-basin cap in the client.
2. One coordinator per basin with a 6-hour interval and faster retries after failures.
3. Retrieval at fixed clock times matched to the model run.
4. One shared coordinator for all basins.

## Decision
We use option 1. Each basin gets its own Home Assistant `DataUpdateCoordinator` with an update interval of 3 h (8 requests a day). A failed retrieval is retried at the next regular tick; since that is at least 3 h later, the 1-hour pause after a 429 always holds. The client also keeps, per basin, the times of its requests in a sliding 24-hour window and refuses a request that would be the 25th; a refused request counts as a failed retrieval. The request history is kept at integration level, so it survives entry reloads (ADR-001) but not Home Assistant restarts (FR-015). Unloading the entry or removing a subentry stops the coordinator (FR-014).

## Consequences
- **Positive:** Standard Home Assistant building block; the interval is one constant. NFR-008 holds with margin, and the cap makes NFR-003 provable even with frequent reloads or restarts. A basin failing does not affect others. During a 48-hour outage there are about 16 attempts.
- **Negative:** The cap and the request history live only in memory and start over with every Home Assistant start, so the first request after a start ignores earlier requests. Specification v0.5 excludes that request from NFR-003. New model runs appear up to 3 h late.
- **Follow-ups:** Coordinator per subentry; request cap in the client with tests for NFR-003 and FR-014.

## Rejected options
**6-hour interval with faster retries** sits exactly on the NFR-008 limit, so any delay breaks it, and it needs its own retry logic that must also respect the 429 pause.

**Fixed clock times** depends on the Alplakes publication time, which is unknown (the reason NFR-004 was replaced by NFR-008).

**One shared coordinator** couples the basins: one failing basin marks all as failed unless custom per-basin error handling is added.

## Sources
- [Fetching data with a coordinator (Home Assistant developer docs)](https://developers.home-assistant.io/docs/integration_fetching_data)
