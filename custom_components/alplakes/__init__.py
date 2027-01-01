"""The Alplakes integration."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONF_BASIN, SUBENTRY_TYPE_BASIN
from .coordinator import AlplakesConfigEntry, BasinCoordinator

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: AlplakesConfigEntry) -> bool:
    """Set up Alplakes from a config entry."""
    entry.runtime_data = {
        subentry.subentry_id: BasinCoordinator(hass, entry, subentry.data[CONF_BASIN])
        for subentry in entry.get_subentries_of_type(SUBENTRY_TYPE_BASIN)
    }
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))

    # Not async_config_entry_first_refresh: it would fail the setup of all basins if
    # one retrieval fails, but basins are independent (ADR-005). The sensors stay
    # unavailable until their first retrieval has succeeded (FR-015).
    for coordinator in entry.runtime_data.values():
        entry.async_create_background_task(
            hass, coordinator.async_refresh(), f"{coordinator.name} first refresh"
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AlplakesConfigEntry) -> bool:
    """Unload an Alplakes config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload_entry(hass: HomeAssistant, entry: AlplakesConfigEntry) -> None:
    """Reload the entry after a change, e.g. an added basin (ADR-001)."""
    await hass.config_entries.async_reload(entry.entry_id)
