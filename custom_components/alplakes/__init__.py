"""The Alplakes integration."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback

from .basin_names import basin_name, readable_identifier
from .const import CONF_BASIN, SUBENTRY_TYPE_BASIN
from .coordinator import (
    AlplakesConfigEntry,
    BasinCoordinator,
    async_forget_other_basins,
)

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: AlplakesConfigEntry) -> bool:
    """Set up Alplakes from a config entry."""
    # Before the update listener is added, because a new title would reload the entry.
    _async_update_titles(hass, entry)
    basins = {
        subentry.subentry_id: subentry.data[CONF_BASIN]
        for subentry in entry.get_subentries_of_type(SUBENTRY_TYPE_BASIN)
    }
    async_forget_other_basins(hass, basins.values())
    entry.runtime_data = {
        subentry_id: BasinCoordinator(hass, entry, basin)
        for subentry_id, basin in basins.items()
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


@callback
def _async_update_titles(hass: HomeAssistant, entry: AlplakesConfigEntry) -> None:
    """Give basins that were added before they had a name their basin name (FR-012).

    Home Assistant stores the title when a basin is added. Any title other than the
    readable identifier stays, because the user may have chosen it.
    """
    for subentry in entry.get_subentries_of_type(SUBENTRY_TYPE_BASIN):
        basin = subentry.data[CONF_BASIN]
        if subentry.title == readable_identifier(basin):
            hass.config_entries.async_update_subentry(
                entry, subentry, title=basin_name(basin)
            )


async def async_unload_entry(hass: HomeAssistant, entry: AlplakesConfigEntry) -> bool:
    """Unload an Alplakes config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: AlplakesConfigEntry) -> None:
    """Drop the data of all basins when the integration is removed (FR-015)."""
    async_forget_other_basins(hass, ())


async def _async_reload_entry(hass: HomeAssistant, entry: AlplakesConfigEntry) -> None:
    """Reload the entry after a change, e.g. an added basin (ADR-001)."""
    await hass.config_entries.async_reload(entry.entry_id)
