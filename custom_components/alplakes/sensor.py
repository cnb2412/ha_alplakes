"""Water temperature sensor for each configured basin."""

from datetime import datetime, timedelta
from typing import override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import CALLBACK_TYPE, HassJob, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .basin_names import basin_name
from .const import ATTRIBUTION, DOMAIN
from .coordinator import (
    AlplakesConfigEntry,
    BasinCoordinator,
    current_temperature,
    next_time_step,
)

SENSOR_KEY = "water_temperature"
ATTR_LAST_SUCCESSFUL_RETRIEVAL = "last_successful_retrieval"

# How long values of the last series are shown while retrievals fail (FR-008).
MAX_OUTAGE = timedelta(hours=48)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AlplakesConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one sensor for each configured basin (FR-003)."""
    for subentry_id, coordinator in entry.runtime_data.items():
        async_add_entities(
            [WaterTemperatureSensor(coordinator)], config_subentry_id=subentry_id
        )


class WaterTemperatureSensor(CoordinatorEntity[BasinCoordinator], SensorEntity):
    """The water temperature of a basin."""

    _attr_has_entity_name = True
    _attr_translation_key = SENSOR_KEY
    _attr_attribution = ATTRIBUTION
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: BasinCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        basin = coordinator.basin
        # ADR-002: the identity must not depend on the basin name, which may change.
        self._attr_unique_id = f"{basin}_{SENSOR_KEY}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, basin)},
            name=basin_name(basin),
            entry_type=DeviceEntryType.SERVICE,
        )
        self._cancel_timer: CALLBACK_TYPE | None = None
        self._timer_job = HassJob(
            self._async_timer_fired,
            f"{coordinator.name} next state change",
            cancel_on_shutdown=True,
        )

    @property
    @override
    def available(self) -> bool:
        """Return whether there is a value to show."""
        # Not super().available: it ends with the first failed retrieval, but the last
        # series bridges an outage (FR-008, ADR-006). There is no data before the first
        # successful retrieval (FR-015).
        data = self.coordinator.data
        return data is not None and dt_util.utcnow() < data.retrieved_at + MAX_OUTAGE

    @property
    @override
    def native_value(self) -> float | None:
        """Return the temperature at the current time."""
        return current_temperature(self.coordinator.data.series, dt_util.utcnow())

    @property
    @override
    def extra_state_attributes(self) -> dict[str, datetime]:
        """Return the time of the last successful retrieval (FR-005)."""
        return {ATTR_LAST_SUCCESSFUL_RETRIEVAL: self.coordinator.data.retrieved_at}

    @override
    async def async_added_to_hass(self) -> None:
        """Start the timer if there is data from before an entry reload."""
        await super().async_added_to_hass()
        self._async_schedule_timer()

    @override
    async def async_will_remove_from_hass(self) -> None:
        """Stop the timer."""
        self._async_stop_timer()
        await super().async_will_remove_from_hass()

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        """Show the result of a retrieval."""
        self._async_schedule_timer()
        super()._handle_coordinator_update()

    @callback
    def _async_timer_fired(self, _: datetime) -> None:
        """Show the next value (FR-004), or the end of the 48 hours (FR-008)."""
        self._async_schedule_timer()
        self.async_write_ha_state()

    @callback
    def _async_schedule_timer(self) -> None:
        """Set the timer to the next state change, replacing an earlier timer.

        This is the next time step or the end of the 48 hours (ADR-006).
        """
        self._async_stop_timer()
        # Nothing changes before the next successful retrieval.
        if not self.available:
            return
        data = self.coordinator.data
        limit = data.retrieved_at + MAX_OUTAGE
        step = next_time_step(data.series, dt_util.utcnow())
        self._cancel_timer = async_track_point_in_utc_time(
            self.hass, self._timer_job, limit if step is None else min(step, limit)
        )

    @callback
    def _async_stop_timer(self) -> None:
        """Stop the timer if it is set."""
        if self._cancel_timer is not None:
            self._cancel_timer()
            self._cancel_timer = None
