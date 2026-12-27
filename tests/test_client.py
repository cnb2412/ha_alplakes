"""Tests for the Alplakes client (STEP-03, ADR-003).

The fixtures were recorded from the live API on 2026-12-27 at 12:32 UTC. Entries were
removed from metadata.json to keep it small; the remaining ones are unchanged.
"""

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from aiohttp import ClientConnectionError
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.alplakes.client import (
    AlplakesBasinUnknownError,
    AlplakesClient,
    AlplakesError,
    AlplakesInvalidDataError,
    AlplakesRateLimitedError,
    AlplakesUnreachableError,
    TimeStep,
)

FIXTURES = Path(__file__).parent / "fixtures"
MANIFEST = Path(__file__).parents[1] / "custom_components/alplakes/manifest.json"

METADATA = json.loads((FIXTURES / "metadata.json").read_text())
SERIES = json.loads((FIXTURES / "point_upperzurich.json").read_text())
UNKNOWN_BASIN = json.loads((FIXTURES / "point_unknown_basin.json").read_text())
NO_DATA = json.loads((FIXTURES / "point_no_data.json").read_text())
VERSION = json.loads(MANIFEST.read_text())["version"]

METADATA_URL = "https://alplakes-api.eawag.ch/simulations/1d/metadata"
SERIES_URL = re.compile(
    r"^https://alplakes-api\.eawag\.ch/simulations/1d/point/simstrat/"
)
RECORDED_AT = "2026-12-27T12:32:00+00:00"

type Call = Callable[[AlplakesClient], Awaitable[object]]


async def get_basins(client: AlplakesClient) -> object:
    """Request the basin list."""
    return await client.async_get_basins()


async def get_series(client: AlplakesClient) -> object:
    """Request a model series."""
    return await client.async_get_series("upperzurich")


both_calls = pytest.mark.parametrize(
    ("call", "url"),
    [(get_basins, METADATA_URL), (get_series, SERIES_URL)],
    ids=["basins", "series"],
)


async def test_fr_012_basin_list_has_no_research_variants(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """FR-012, UC-001-AC2 (partly): all basins except `_python_enkf` variants."""
    aioclient_mock.get(METADATA_URL, json=METADATA)

    basins = await AlplakesClient(hass).async_get_basins()

    assert sorted(basins) == ["aegeri", "lucerneurnersee", "upperzurich"]


async def test_fr_004_series_request_and_time_steps(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """FR-004: top layer (depth 0) from 6 h before now to an open end."""
    freezer.move_to(RECORDED_AT)
    aioclient_mock.get(SERIES_URL, json=SERIES)

    series = await AlplakesClient(hass).async_get_series("upperzurich")

    assert aioclient_mock.call_count == 1
    url = aioclient_mock.mock_calls[0][1]
    basin, start, end, depth = url.path.split("/")[-4:]
    assert (basin, start, depth) == ("upperzurich", "202612270632", "0")
    assert re.fullmatch(r"\d{12}", end)
    assert int(end[:4]) >= 2090
    assert len(series) == 38
    assert series[0] == TimeStep(
        datetime(2026, 12, 27, 7, 0, 2, 880000, tzinfo=UTC), 7.475
    )
    assert series[-1].temperature == 7.398


async def test_fr_004_time_steps_without_value_are_skipped(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """FR-004: a time step always has a value (glossary)."""
    freezer.move_to(RECORDED_AT)
    response = deepcopy(SERIES)
    response["variables"]["T"]["data"][1] = None
    aioclient_mock.get(SERIES_URL, json=response)

    series = await AlplakesClient(hass).async_get_series("upperzurich")

    assert len(series) == 37
    assert [step.temperature for step in series[:2]] == [7.475, 7.529]


@both_calls
async def test_nfr_005_every_request_carries_user_agent(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    call: Call,
    url: Any,
) -> None:
    """NFR-005, UC-002-AC5 (partly): name, version and public repository URL."""
    freezer.move_to(RECORDED_AT)
    aioclient_mock.get(url, json=METADATA if call is get_basins else SERIES)

    await call(AlplakesClient(hass))

    assert [request[3]["User-Agent"] for request in aioclient_mock.mock_calls] == [
        f"ha-alplakes/{VERSION} (+https://github.com/cnb2412/ha_alplakes)"
    ]


@both_calls
async def test_step_03_every_request_has_a_timeout(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, call: Call, url: Any
) -> None:
    """STEP-03: a request that never ends counts as unreachable."""

    async def hang(*_: object) -> AiohttpClientMockResponse:
        await asyncio.Event().wait()
        raise AssertionError("not reached")

    aioclient_mock.get(url, side_effect=hang)

    with (
        patch("custom_components.alplakes.client.REQUEST_TIMEOUT", 0.01),
        pytest.raises(AlplakesUnreachableError),
    ):
        async with asyncio.timeout(5):
            await call(AlplakesClient(hass))


@both_calls
@pytest.mark.parametrize(
    ("response", "error"),
    [
        ({"exc": ClientConnectionError()}, AlplakesUnreachableError),
        ({"status": 500}, AlplakesUnreachableError),
        ({"status": 502}, AlplakesUnreachableError),
        ({"status": 429}, AlplakesRateLimitedError),
        ({"status": 403}, AlplakesInvalidDataError),
        ({"status": 422, "json": {"detail": []}}, AlplakesInvalidDataError),
        ({"status": 400, "text": "no json"}, AlplakesInvalidDataError),
        ({"text": "no json"}, AlplakesInvalidDataError),
        ({"json": None, "text": "null"}, AlplakesInvalidDataError),
        ({"json": []}, AlplakesInvalidDataError),
        ({"json": {}}, AlplakesInvalidDataError),
    ],
)
async def test_step_03_failures_map_to_error_kinds(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    call: Call,
    url: Any,
    response: dict[str, Any],
    error: type[AlplakesError],
) -> None:
    """STEP-03 (ADR-003): both calls report failures as one of the error kinds."""
    aioclient_mock.get(url, **response)

    with pytest.raises(AlplakesError) as raised:
        await call(AlplakesClient(hass))

    assert raised.type is error


@pytest.mark.parametrize(
    ("status", "body", "error"),
    [
        (400, UNKNOWN_BASIN, AlplakesBasinUnknownError),
        (404, {"detail": "Not Found"}, AlplakesBasinUnknownError),
        (400, NO_DATA, AlplakesInvalidDataError),
    ],
)
async def test_step_03_basin_unknown_differs_from_no_data(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    status: int,
    body: dict[str, Any],
    error: type[AlplakesError],
) -> None:
    """STEP-03 (ADR-003): Alplakes answers both cases with HTTP 400."""
    aioclient_mock.get(SERIES_URL, status=status, json=body)

    with pytest.raises(AlplakesError) as raised:
        await AlplakesClient(hass).async_get_series("doesnotexist")

    assert raised.type is error


def _wrong_unit(response: dict[str, Any]) -> None:
    response["variables"]["T"]["unit"] = "K"


def _no_temperature(response: dict[str, Any]) -> None:
    del response["variables"]["T"]


def _lengths_differ(response: dict[str, Any]) -> None:
    response["time"].pop()


def _no_values(response: dict[str, Any]) -> None:
    response["variables"]["T"]["data"] = [None] * len(response["time"])


def _only_future_values(response: dict[str, Any]) -> None:
    # The first two time steps (07:00 and 10:00) are not later than 12:32.
    response["variables"]["T"]["data"][:2] = [None, None]


def _bad_time(response: dict[str, Any]) -> None:
    response["time"][0] = "yesterday"


def _time_without_zone(response: dict[str, Any]) -> None:
    response["time"] = [time.removesuffix("+00:00") for time in response["time"]]


def _bad_value(response: dict[str, Any]) -> None:
    response["variables"]["T"]["data"][0] = "warm"


@pytest.mark.parametrize(
    "change",
    [
        _wrong_unit,
        _no_temperature,
        _lengths_differ,
        _no_values,
        _only_future_values,
        _bad_time,
        _time_without_zone,
        _bad_value,
    ],
)
async def test_step_03_unusable_series_is_invalid_data(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    change: Callable[[dict[str, Any]], None],
) -> None:
    """STEP-03 (ADR-003, ADR-006): unexpected shape, unit or no current value."""
    freezer.move_to(RECORDED_AT)
    response = deepcopy(SERIES)
    change(response)
    aioclient_mock.get(SERIES_URL, json=response)

    with pytest.raises(AlplakesInvalidDataError):
        await AlplakesClient(hass).async_get_series("upperzurich")
