# ADR-008: Pre-commit hooks and secret scanning

Status: Accepted | Date: 2027-01-01

## Context
The repository is public (NFR-001), so a password, token or private key is exposed as soon as it is pushed. Nothing checks for this today. Lint and type errors show up only in CI or when the checks are run by hand. ADR-007 defines the tooling but covers neither local Git hooks nor secret scanning. This ADR extends ADR-007; it does not supersede it.

## Decision drivers
- A secret must be stopped before it leaves the developer's machine.
- Definition of done (CLAUDE.md): lint and typecheck are clean.
- ADR-007: one tool version for local runs and CI.
- Best-effort maintenance (brief).

## Considered options
1. `pre-commit` hooks with Betterleaks, plus a Betterleaks scan in CI.
2. The same with gitleaks.
3. Secret scanning in CI only.
4. Local hooks only.

## Decision
We use option 1:
- `pre-commit` is a development dependency managed by `uv`.
- Betterleaks scans the staged changes on every commit. Workflow *ci* also scans the Git history.
- General hooks check for private keys, merge conflicts, large files, JSON, YAML and TOML syntax, trailing whitespace and the end of files.
- ruff and mypy run as local hooks through `uv run`, so `uv.lock` alone determines their versions. pytest stays out of the hooks to keep commits fast.
- The hooks are configured in `.pre-commit-config.yaml`, because pre-commit does not read `pyproject.toml`. This is an exception to the ADR-007 rule that all tool settings live in `pyproject.toml`.

## Consequences
- **Positive:** Most leaks are stopped before they are committed. Skipped or missing hooks are caught in CI. Lint and type errors show up earlier.
- **Negative:** Commits take longer. The hooks must be installed once per clone. Two more tools need updates. Scanning relies on patterns, so it does not find every password and can report false positives.
- **Follow-ups:** A secret found in CI is already public. It must be revoked at once; removing it from the Git history is not enough.

## Rejected options
**gitleaks** is mature and widely used, but its README announces security patches only and names Betterleaks as the author's new focus.

**CI only** finds a secret after it has been published.

**Local hooks only** can be skipped with `git commit --no-verify` or may not be installed on a new machine.

## Sources
- [gitleaks README (maintenance status)](https://github.com/gitleaks/gitleaks)
- [Betterleaks](https://github.com/betterleaks/betterleaks)
- [pre-commit](https://pre-commit.com/)
