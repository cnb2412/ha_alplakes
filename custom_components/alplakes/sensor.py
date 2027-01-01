"""Water temperature sensor for each configured basin."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .basin_names import basin_name
from .const import CONF_BASIN, DOMAIN, SUBENTRY_TYPE_BASIN

SENSOR_KEY = "water_temperature"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one sensor for each configured basin (FR-003)."""
    for subentry in entry.get_subentries_of_type(SUBENTRY_TYPE_BASIN):
        async_add_entities(
            [WaterTemperatureSensor(subentry.data[CONF_BASIN])],
            config_subentry_id=subentry.subentry_id,
        )


class WaterTemperatureSensor(SensorEntity):
    """The water temperature of a basin."""

    _attr_has_entity_name = True
    _attr_translation_key = SENSOR_KEY
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_should_poll = False
    # FR-015: there is no value before the first retrieval, which follows in STEP-06.
    _attr_available = False

    def __init__(self, basin: str) -> None:
        """Initialize the sensor."""
        # ADR-002: the identity must not depend on the basin name, which may change.
        self._attr_unique_id = f"{basin}_{SENSOR_KEY}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, basin)},
            name=basin_name(basin),
            entry_type=DeviceEntryType.SERVICE,
        )
