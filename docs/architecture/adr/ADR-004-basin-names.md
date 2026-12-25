# ADR-004: Basin names from a data file in the integration

Status: Proposed | Date: 2026-12-25

## Context
FR-012 requires an English name, maintained by the project, for each known basin, and a readable form of the identifier for unknown basins. The Alplakes metadata endpoint returns identifiers only. The Alplakes website uses an undocumented list with names in four languages, which has no entries for the 12 split basins (e.g. `upperzurich`, `lucerneurnersee`).

## Decision drivers
- FR-012, UC-001 A2: known basins with their English name, unknown basins with a readable identifier.
- FR-009: names must not affect identity (met by ADR-002).
- Best-effort maintenance (brief): changes by pull request, no extra infrastructure.
- Constraint NFR-001: the result must pass hassfest.

## Considered options
1. One data file in the integration (identifier → English name), maintained by pull request.
2. Home Assistant translation files.
3. Fetch the website list at runtime or with a scheduled script.

## Decision
We use option 1. A single data file maps each basin identifier to its English name. It is created once from the English names in the website list, plus hand-written names for the 12 split basins, and is then maintained by pull request. A basin missing from the file is shown by a readable form of its identifier (FR-012). A test checks the file format and that names are unique.

## Consequences
- **Positive:** No runtime dependency on an undocumented source. Names are reviewed in pull requests. The file is easy to test.
- **Negative:** New basins from Alplakes show the fallback until someone adds a name in a release.
- **Follow-ups:** Generate the file once; write the fallback formatter; format and uniqueness test.

## Rejected options
**Translation files** are meant for multilingual UI text; using them for names invites multilingual names, which the spec excludes (English only).

**Fetching the website list** relies on an undocumented source that can change without notice, and a scheduled script adds infrastructure without serving a goal.

## Sources
- [Alplakes website basin list (undocumented)](https://alplakes-eawag.s3.eu-central-1.amazonaws.com/static/website/metadata/master/list.json)
