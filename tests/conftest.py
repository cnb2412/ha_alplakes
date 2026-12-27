"""Shared fixtures for the Alplakes tests."""

import pytest

# Import our package before Home Assistant starts. Otherwise the test package's own
# custom_components package is imported first and hides ours ("Integration not found").
import custom_components.alplakes  # noqa: F401


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Let Home Assistant load integrations from custom_components/ in every test."""
