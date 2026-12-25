# ADR-001: One config entry with one subentry per basin

Status: Accepted | Date: 2026-12-25

## Context
The lake swimmer adds one or more basins through the Home Assistant UI only (FR-001, FR-006). Each basin is handled independently, a basin can't be configured twice, and removing a basin removes its sensor and stops all requests for it (FR-007, FR-014). Home Assistant offers three ways to model this: one config entry per basin, one config entry with config subentries (Home Assistant 2025.3 and later), or one config entry whose options hold a basin list.

## Decision drivers
- FR-001, NFR-002: setup through the UI only, in under 5 minutes.
- FR-006: several different basins at once; a duplicate is rejected.
- FR-007, FR-014: removing a basin removes its sensor and ends its requests.
- Constraint NFR-001: passes HACS and Home Assistant validation.
- Best-effort maintenance (brief): little custom configuration code.

## Considered options
1. One config entry per basin.
2. One "Alplakes" config entry; each basin is a config subentry.
3. One config entry; the basins are a list in its options flow.

## Decision
We use option 2. The first basin and the config entry are created in one flow (UC-001 A1); further basins are added with "Add basin" on the existing entry. The integration allows a single config entry. The duplicate check (FR-006) runs over the existing subentries, keyed by the Alplakes basin identifier. Each subentry gets its own device and its own coordinator (ADR-005), so basins stay independent. Removing a subentry reloads the entry; the removed basin's coordinator is not set up again (FR-007, FR-014).

## Consequences
- **Positive:** Basins appear grouped under one integration entry, which is the current Home Assistant pattern for "one service, many items". The duplicate check and removal are standard flows.
- **Negative:** Subentries are newer than plain config entries and are less widely used by custom integrations, so fewer examples exist. Adding or removing a basin reloads the whole entry, which causes one extra retrieval for every other basin (bounded by ADR-005).
- **Follow-ups:** Config flow with a basin step shared by the entry flow and the subentry flow; single-entry guard; reload on subentry change. Minimum Home Assistant version is set in ADR-007.

## Rejected options
**One config entry per basin** is the simplest and best-known pattern, used by the reference integration. It scatters basins over many entries, needs a separate duplicate check over entries, and loses the grouping that subentries give for free.

**Basin list in the options flow** keeps one entry but makes adding and removing a basin an edit of a list. Removal does not use the standard "delete" action, and FR-007 and FR-014 need custom diff logic.

## Sources
- [Config subentries (Home Assistant developer blog, 2025-02-16)](https://developers.home-assistant.io/blog/2025/02/16/config-subentries)
- [Config subentry flow changes (2025-03-24)](https://developers.home-assistant.io/blog/2025/03/24/config-subentry-flow-changes)
- [Devices are restricted to a single config entry and at most one subentry (2026-07-21)](https://developers.home-assistant.io/blog/2026/07/21/device-registry-single-config-entry)
