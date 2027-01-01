"""Fair-use limits for model series requests (NFR-003, ADR-005)."""

from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

MAX_REQUESTS = 24
WINDOW = timedelta(hours=24)
RATE_LIMIT_PAUSE = timedelta(hours=1)


class RequestCap:
    """Decide whether a model series request may be sent now."""

    def __init__(self) -> None:
        """Start without any earlier requests."""
        self._requests: dict[str, list[datetime]] = {}
        self._rate_limited_at: datetime | None = None

    @callback
    def async_acquire(self, basin: str) -> bool:
        """Count a request for the basin, or return False if it must not be sent."""
        now = dt_util.utcnow()
        # UC-005-AC3: the pause applies to all basins, not only to the rejected one.
        if (
            self._rate_limited_at is not None
            and now - self._rate_limited_at <= RATE_LIMIT_PAUSE
        ):
            return False

        recent = [
            time for time in self._requests.get(basin, []) if now - time <= WINDOW
        ]
        allowed = len(recent) < MAX_REQUESTS
        if allowed:
            recent.append(now)
        self._requests[basin] = recent
        return allowed

    @callback
    def async_rate_limited(self) -> None:
        """Start the pause, because Alplakes has just answered with HTTP 429."""
        self._rate_limited_at = dt_util.utcnow()


DATA_REQUEST_CAP: HassKey[RequestCap] = HassKey(f"{DOMAIN}_request_cap")


@callback
def async_get_request_cap(hass: HomeAssistant) -> RequestCap:
    """Return the request cap shared by all basins.

    It is never removed while Home Assistant runs: every reload of the entry retrieves
    at once, so the limits only hold if the history survives it (ADR-005).
    """
    return hass.data.setdefault(DATA_REQUEST_CAP, RequestCap())
