"""Regular retrieval of the model series of a basin (ADR-005)."""

import logging
from collections.abc import Container, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import override

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .client import AlplakesClient, AlplakesError, TimeStep
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

UPDATE_INTERVAL = timedelta(hours=3)

# The coordinators of an entry, by the ID of the subentry of their basin.
type AlplakesConfigEntry = ConfigEntry[dict[str, BasinCoordinator]]


@dataclass(frozen=True)
class BasinData:
    """The result of the last successful retrieval for a basin."""

    series: list[TimeStep]
    retrieved_at: datetime


# The last successful retrieval of each configured basin, by basin identifier. Kept
# outside the entry, because every added or removed basin reloads it, which must not end
# the bridging (FR-008). In memory only, so a restart starts without data (FR-015).
DATA_LAST_RETRIEVALS: HassKey[dict[str, BasinData]] = HassKey(
    f"{DOMAIN}_last_retrievals"
)


@callback
def async_forget_other_basins(hass: HomeAssistant, basins: Container[str]) -> None:
    """Drop the data of all basins except the given ones.

    A basin that is removed and added again must start without a value (FR-015).
    """
    retrievals = hass.data.get(DATA_LAST_RETRIEVALS, {})
    for basin in [basin for basin in retrievals if basin not in basins]:
        del retrievals[basin]


class BasinCoordinator(DataUpdateCoordinator[BasinData]):
    """Retrieve the model series of one basin."""

    config_entry: AlplakesConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: AlplakesConfigEntry, basin: str
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {basin}",
            update_interval=UPDATE_INTERVAL,
        )
        self.basin = basin
        self._client = AlplakesClient(hass)
        self._last_retrievals = hass.data.setdefault(DATA_LAST_RETRIEVALS, {})
        if basin in self._last_retrievals:
            self.data = self._last_retrievals[basin]

    @override
    async def _async_update_data(self) -> BasinData:
        """Retrieve the model series."""
        try:
            series = await self._client.async_get_series(self.basin)
        except AlplakesError as err:
            raise UpdateFailed(str(err)) from err
        data = BasinData(series, retrieved_at=dt_util.utcnow())
        self._last_retrievals[self.basin] = data
        return data


def current_temperature(series: Iterable[TimeStep], now: datetime) -> float | None:
    """Return the value of the latest time step not later than now (FR-004)."""
    past = [step for step in series if step.time <= now]
    if not past:
        return None
    return max(past, key=lambda step: step.time).temperature


def next_time_step(series: Iterable[TimeStep], now: datetime) -> datetime | None:
    """Return the time of the earliest time step later than now, if any."""
    return min((step.time for step in series if step.time > now), default=None)
