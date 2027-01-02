"""Tests for the basin names (FR-012, ADR-004)."""

import re
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.alplakes.basin_names import BASIN_NAMES, basin_name

from .test_sensor import GET_SERIES, get_state, series, set_up_basins


def test_adr_004_names_are_well_formed_and_unique() -> None:
    """ADR-004, FR-012: each identifier has a clean name that no other basin has."""
    assert BASIN_NAMES
    for basin, name in BASIN_NAMES.items():
        assert re.fullmatch(r"[a-z0-9_]+", basin), basin
        assert name, basin
        assert name == " ".join(name.split()), basin
    names = [name.casefold() for name in BASIN_NAMES.values()]
    assert len(set(names)) == len(names)


@pytest.mark.parametrize(
    ("basin", "name"),
    [
        ("geneva", "Lake Geneva"),
        ("lucerneurnersee", "Lake Lucerne – Urnersee"),
        ("new_lake", "New Lake"),
    ],
    ids=["website_list", "split_basin", "unknown_basin"],
)
def test_fr_012_basin_name(basin: str, name: str) -> None:
    """FR-012: known basins have a name, unknown ones a readable identifier."""
    assert basin_name(basin) == name


async def test_uc_003_ac3_new_basin_name_keeps_the_identity(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """UC-003-AC3, FR-009: an update changes the name, but not the sensor's identity."""
    with patch(GET_SERIES, AsyncMock(return_value=series(5.0))):
        entry = await set_up_basins(hass, "upperzurich")
        [before] = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
        assert await hass.config_entries.async_unload(entry.entry_id)

        with patch.dict(BASIN_NAMES, {"upperzurich": "Corrected Name"}):
            assert await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done(wait_background_tasks=True)

    [after] = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    assert (after.id, after.unique_id, after.entity_id, after.device_id) == (
        before.id,
        before.unique_id,
        before.entity_id,
        before.device_id,
    )
    assert after.device_id is not None
    device = device_registry.async_get(after.device_id)
    assert device is not None
    assert device.name == "Corrected Name"
    state = get_state(hass, after.entity_id)
    assert state.name == "Corrected Name Water temperature"
    assert float(state.state) == 5.0


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        ("Upperzurich", "Lake Zurich – Upper Lake"),
        ("My swimming spot", "My swimming spot"),
    ],
    ids=["readable_identifier", "own_title"],
)
async def test_fr_012_stored_title_gets_the_basin_name(
    hass: HomeAssistant, stored: str, expected: str
) -> None:
    """FR-012: a basin added before it had a name gets it; an own title stays."""
    get_series = AsyncMock(return_value=series(5.0))
    with patch(GET_SERIES, get_series):
        entry = await set_up_basins(hass, "upperzurich", title=stored)

    assert entry.state is ConfigEntryState.LOADED
    [subentry] = entry.subentries.values()
    assert subentry.title == expected
    # The new title must not reload the entry, which would send another request.
    assert get_series.await_count == 1
