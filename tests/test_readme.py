"""Tests for the statements that the user documentation must make (NFR-007)."""

from pathlib import Path

import pytest

from custom_components.alplakes.const import ATTRIBUTION

README = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "statement",
    [
        "simulated by a lake model, not measured",
        "accuracy varies by lake",
        "https://www.alplakes.eawag.ch/performance",
        ATTRIBUTION,
    ],
)
def test_nfr_007_readme_states(statement: str) -> None:
    """NFR-007: simulated values, accuracy with a link, and the attribution."""
    assert statement in README
