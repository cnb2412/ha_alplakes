# ADR-007: Development tooling, CI, release and minimum Home Assistant version

Status: Accepted | Date: 2026-12-25

## Context
The definition of done requires passing tests, clean lint and typecheck, and a test referencing each implemented FR and UC. NFR-001 requires zero errors in HACS and Home Assistant validation. HACS recognises versions by GitHub releases whose tag matches the version in `manifest.json`. Home Assistant 2026.12.3 requires Python 3.14.2 or later. `pytest-homeassistant-custom-component` is built daily and pins exactly one Home Assistant version (0.13.375 pins 2026.10.4). The reference integration uses `pyproject.toml`, ruff, mypy, pytest with that test package, and separate GitHub workflows.

## Decision drivers
- Constraint NFR-001: zero errors in HACS and Home Assistant validation.
- Definition of done (CLAUDE.md): tests, lint and typecheck enforced.
- G-03: a full season without manual fixes, so regressions from Home Assistant updates must show up early.
- G-04: HACS default store requirements (releases, validation).
- Best-effort maintenance (brief).

## Considered options
1. Setup like the reference integration, kept small: ruff, mypy, pytest in CI, plus HACS and hassfest validation; manual GitHub releases.
2. Only HACS and hassfest validation in CI; tests, lint and typecheck run locally.
3. Option 1 plus automated releases from Conventional Commits (e.g. release-please).

## Decision
We use option 1:
- Python 3.14; `uv` manages the development environment; all tool settings live in `pyproject.toml`.
- ruff for lint and format, mypy in strict mode, pytest with `pytest-homeassistant-custom-component`.
- Workflow *validate*: `home-assistant/actions/hassfest` and `hacs/action` (category `integration`) on push, pull request and a daily schedule.
- Workflow *ci*: ruff, mypy and pytest on push and pull request.
- Release: the owner creates a GitHub release with tag `vX.Y.Z`; a workflow checks that the tag matches the version in `manifest.json`.
- Dependabot keeps GitHub Actions and the test package current.
- Minimum Home Assistant version in `hacs.json`: the version pinned by the test package, today 2026.10.0. It is raised whenever the pinned version moves past a change we rely on.

## Consequences
- **Positive:** Every pull request is checked against NFR-001 and the definition of done. A breaking Home Assistant change shows up through the daily validation and Dependabot updates, before the owner's instance updates.
- **Negative:** Several tools to keep current; tests run against one Home Assistant version only, so older versions above the minimum are not tested. Releases and changelog are manual.
- **Follow-ups:** Repository scaffolding (`pyproject.toml`, `hacs.json`, `manifest.json`, workflows, Dependabot) as the first plan step. Required status checks and branch protection are set by the owner through infrastructure as code, not by this project.

## Rejected options
**Validation only** saves little and leaves the definition of done unenforced; a Home Assistant update that breaks the integration would show up only on the owner's instance (risk for G-03).

**Automated releases** add a bot with write permissions and another tool for a few releases a year. They can be added on top of option 1 later.

## Sources
- [homeassistant on PyPI (2026.12.3, Python ≥ 3.14.2)](https://pypi.org/project/homeassistant/)
- [pytest-homeassistant-custom-component on PyPI](https://pypi.org/project/pytest-homeassistant-custom-component)
- [hacs/action](https://github.com/hacs/action) and [HACS action docs](https://experimental.hacs.xyz/docs/publish/action/)
- [home-assistant/actions (hassfest)](https://github.com/home-assistant/actions)
- [Reference integration prusuino/ha_swiss_avalanche_bulletin](https://github.com/prusuino/ha_swiss_avalanche_bulletin)
