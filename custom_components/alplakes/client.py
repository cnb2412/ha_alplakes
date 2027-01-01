"""Client for the two Alplakes API calls the integration needs (ADR-003)."""

import asyncio
from datetime import datetime, timedelta
from http import HTTPStatus
from typing import Any, NamedTuple

from aiohttp import ClientError
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util
from homeassistant.util.json import json_loads

from .const import DOMAIN, REPOSITORY_URL
from .request_cap import async_get_request_cap

API_URL = "https://alplakes-api.eawag.ch"
MODEL = "simstrat"
RESEARCH_VARIANT_SUFFIX = "_python_enkf"
TEMPERATURE_UNIT = "degC"

# Seconds. The basin list alone took 9 s when measured on 2026-12-27.
REQUEST_TIMEOUT = 30.0

SERIES_LOOKBACK = timedelta(hours=6)
# Far in the future, so that one request returns the whole forecast.
SERIES_END = "209912312359"


class AlplakesError(Exception):
    """A request to Alplakes failed."""


class AlplakesUnreachableError(AlplakesError):
    """Alplakes did not answer, or answered with a server error."""


class AlplakesRateLimitedError(AlplakesError):
    """Alplakes rejected the request as too frequent (HTTP 429)."""


class AlplakesBasinUnknownError(AlplakesError):
    """Alplakes does not offer the requested basin."""


class AlplakesInvalidDataError(AlplakesError):
    """Alplakes answered with something the integration cannot use."""


class AlplakesRequestRefusedError(AlplakesError):
    """The request was not sent, to respect the fair-use limits (NFR-003)."""


class TimeStep(NamedTuple):
    """The top-layer temperature (°C) of a basin at one point in time."""

    time: datetime
    temperature: float


class AlplakesClient:
    """Retrieve the basin list and model series from Alplakes."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the client."""
        self._hass = hass

    async def async_get_basins(self) -> list[str]:
        """Return the identifiers of all basins except research variants (FR-012)."""
        status, body = await self._async_get("/simulations/1d/metadata")
        if status != HTTPStatus.OK:
            raise AlplakesInvalidDataError(f"Unexpected HTTP status {status}")
        return _parse_basins(body)

    async def async_get_series(self, basin: str) -> list[TimeStep]:
        """Return the top-layer model series of a basin, including the forecast."""
        # NFR-003 limits model series requests only, not the basin list.
        request_cap = async_get_request_cap(self._hass)
        if not request_cap.async_acquire(basin):
            raise AlplakesRequestRefusedError(
                f"Request for {basin} not sent, to respect the fair-use limits"
            )

        now = dt_util.utcnow()
        start = (now - SERIES_LOOKBACK).strftime("%Y%m%d%H%M")
        try:
            # Depth 0 returns the closest computed depth, which is the top layer
            # (FR-004).
            status, body = await self._async_get(
                f"/simulations/1d/point/{MODEL}/{basin}/{start}/{SERIES_END}/0"
            )
        except AlplakesRateLimitedError:
            request_cap.async_rate_limited()
            raise
        if _is_basin_unknown(status, body, basin):
            raise AlplakesBasinUnknownError(f"Alplakes does not offer {basin}")
        if status != HTTPStatus.OK:
            raise AlplakesInvalidDataError(f"Unexpected HTTP status {status}")
        return _parse_series(body, now)

    async def _async_get(self, path: str) -> tuple[int, bytes]:
        """Send a request and return the status and body of the answer."""
        integration = await async_get_integration(self._hass, DOMAIN)
        # NFR-005: this is the only place that sends requests.
        user_agent = f"ha-alplakes/{integration.version} (+{REPOSITORY_URL})"
        try:
            async with (
                asyncio.timeout(REQUEST_TIMEOUT),
                async_get_clientsession(self._hass).get(
                    f"{API_URL}{path}", headers={"User-Agent": user_agent}
                ) as response,
            ):
                status = response.status
                # Before reading the body: if that fails, the pause must still start
                # (NFR-003).
                if status == HTTPStatus.TOO_MANY_REQUESTS:
                    raise AlplakesRateLimitedError("Too many requests")
                body = await response.read()
        except (ClientError, TimeoutError) as err:
            raise AlplakesUnreachableError(f"Request failed: {err!r}") from err

        if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise AlplakesUnreachableError(f"HTTP status {status}")
        return status, body


def _is_basin_unknown(status: int, body: bytes, basin: str) -> bool:
    """Tell an unknown basin from other rejected requests.

    Alplakes answers with HTTP 400 both for an unknown basin and for a period without
    data. Only the message differs, and only the first one names the basin.
    """
    if status == HTTPStatus.NOT_FOUND:
        return True
    return (
        status == HTTPStatus.BAD_REQUEST
        and f"not available for {basin} ".encode() in body
    )


def _parse_basins(body: bytes) -> list[str]:
    """Read the basin identifiers from the metadata answer."""
    try:
        metadata: Any = json_loads(body)
        basins = [
            lake["name"]
            for model in metadata
            if model["model"] == MODEL
            for lake in model["lakes"]
            if not lake["name"].endswith(RESEARCH_VARIANT_SUFFIX)
        ]
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        raise AlplakesInvalidDataError(f"Unexpected basin list: {err!r}") from err
    if not basins:
        raise AlplakesInvalidDataError("The basin list is empty")
    return basins


def _parse_series(body: bytes, now: datetime) -> list[TimeStep]:
    """Read the time steps from the point answer."""
    try:
        answer: Any = json_loads(body)
        temperature = answer["variables"]["T"]
        unit = temperature["unit"]
        series = [
            TimeStep(datetime.fromisoformat(time), float(value))
            for time, value in zip(answer["time"], temperature["data"], strict=True)
            if value is not None
        ]
        # Raises TypeError if the times have no time zone.
        has_current_value = any(step.time <= now for step in series)
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        raise AlplakesInvalidDataError(f"Unexpected model series: {err!r}") from err
    if unit != TEMPERATURE_UNIT:
        raise AlplakesInvalidDataError(f"Unexpected temperature unit {unit!r}")
    # ADR-006: without a value for the current time, the retrieval has failed.
    if not has_current_value:
        raise AlplakesInvalidDataError("No time step up to the current time")
    return series
