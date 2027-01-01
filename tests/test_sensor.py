"""Tests for the water temperature sensor."""

from unittest.mock import patch

from homeassistant.config_entries import ConfigSubentryData
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry


async def set_up_basin(hass: HomeAssistant) -> MockConfigEntry:
    """Set up an entry with one configured basin."""
    entry = MockConfigEntry(
        domain="alplakes",
        title="Alplakes",
        subentries_data=[
            ConfigSubentryData(
                data={"basin": "upperzurich"},
                subentry_type="basin",
                title="Upperzurich",
                unique_id="upperzurich",
            )
        ],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_uc_001_ac3_sensor_is_unavailable_before_first_retrieval(
    hass: HomeAssistant,
) -> None:
    """UC-001-AC3, FR-015: no value before a retrieval succeeded."""
    await set_up_basin(hass)

    state = hass.states.get("sensor.upperzurich_water_temperature")
    assert state is not None
    assert state.state == STATE_UNAVAILABLE
    assert state.name == "Upperzurich Water temperature"
    assert state.attributes["device_class"] == "temperature"


async def test_adr_002_identity_does_not_depend_on_the_basin_name(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """ADR-002, FR-009 (partly): identity comes from the basin identifier."""
    with patch(
        "custom_components.alplakes.sensor.basin_name", return_value="Another name"
    ):
        entry = await set_up_basin(hass)

    [sensor] = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    assert sensor.unique_id == "upperzurich_water_temperature"
    assert sensor.config_subentry_id == next(iter(entry.subentries))
    assert sensor.device_id is not None
    device = device_registry.async_get(sensor.device_id)
    assert device is not None
    assert device.identifiers == {("alplakes", "upperzurich")}
    assert device.name == "Another name"
