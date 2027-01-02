"""Tests for removing a basin (UC-004).

Basins are removed with the command that the Home Assistant UI sends.
"""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import timedelta
from unittest.mock import patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_USER, ConfigEntry, ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.alplakes.client import TimeStep

from .test_client import METADATA, METADATA_URL, SERIES_URL
from .test_request_cap import START, answer_with, count_requests
from .test_sensor import GET_SERIES, SENSOR, get_state, set_up_basins

OTHER_SENSOR = "sensor.lake_aegeri_water_temperature"


type RemoveBasin = Callable[[ConfigEntry, str], Awaitable[None]]


@pytest.fixture(autouse=True)
def start_time(freezer: FrozenDateTimeFactory) -> None:
    """Set the time before the access token for the UI is issued."""
    freezer.move_to(START)


@pytest.fixture
async def remove_basin(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> RemoveBasin:
    """Return a function that removes a basin as the UI does."""
    assert await async_setup_component(hass, "config", {})
    client = await hass_ws_client(hass)

    async def remove(entry: ConfigEntry, basin: str) -> None:
        [subentry_id] = [
            s.subentry_id for s in entry.subentries.values() if s.data["basin"] == basin
        ]
        await client.send_json_auto_id(
            {
                "type": "config_entries/subentries/delete",
                "entry_id": entry.entry_id,
                "subentry_id": subentry_id,
            }
        )
        assert (await client.receive_json())["success"]
        # Does not wait for retrievals: one that is not cancelled would block the test.
        await hass.async_block_till_done()

    return remove


async def pass_time(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hours: int
) -> None:
    """Let the time pass in steps of one hour."""
    for _ in range(hours):
        freezer.tick(timedelta(hours=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)


async def test_uc_004_ac1_basin_and_sensor_are_removed(
    hass: HomeAssistant,
    remove_basin: RemoveBasin,
    aioclient_mock: AiohttpClientMocker,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """UC-004-AC1, FR-007: nothing of the basin is left, even if it was the last."""
    answer_with(aioclient_mock)
    entry = await set_up_basins(hass, "upperzurich")
    assert get_state(hass).state != STATE_UNAVAILABLE

    await remove_basin(entry, "upperzurich")

    assert not entry.subentries
    assert hass.states.async_all("sensor") == []
    assert er.async_entries_for_config_entry(entity_registry, entry.entry_id) == []
    assert dr.async_entries_for_config_entry(device_registry, entry.entry_id) == []
    # The integration stays, so that the user can add another basin to it.
    assert entry.state is ConfigEntryState.LOADED


async def test_uc_004_ac2_ac3_requests_end_only_for_the_removed_basin(
    hass: HomeAssistant,
    remove_basin: RemoveBasin,
    aioclient_mock: AiohttpClientMocker,
    entity_registry: er.EntityRegistry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """UC-004-AC2, UC-004-AC3, FR-014: the other basin keeps being updated."""
    answer_with(aioclient_mock)
    entry = await set_up_basins(hass, "upperzurich", "aegeri")
    assert count_requests(aioclient_mock, "upperzurich") == 1
    other = entity_registry.async_get(OTHER_SENSOR)
    assert other is not None

    answer_with(aioclient_mock)  # Forgets the earlier requests.
    await remove_basin(entry, "upperzurich")
    await pass_time(hass, freezer, 24)

    assert count_requests(aioclient_mock, "upperzurich") == 0
    assert hass.states.get(SENSOR) is None

    assert count_requests(aioclient_mock, "aegeri") >= 8
    assert [s.data["basin"] for s in entry.subentries.values()] == ["aegeri"]
    unchanged = entity_registry.async_get(OTHER_SENSOR)
    assert unchanged is not None
    assert (unchanged.id, unchanged.unique_id) == (other.id, other.unique_id)
    state = get_state(hass, OTHER_SENSOR)
    assert state.state != STATE_UNAVAILABLE
    age = START + timedelta(hours=24) - state.attributes["last_successful_retrieval"]
    assert age < timedelta(hours=4)


async def test_fr_014_no_requests_after_the_integration_is_removed(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """FR-007, FR-014: removing the integration removes all its basins."""
    answer_with(aioclient_mock)
    entry = await set_up_basins(hass, "upperzurich", "aegeri")

    answer_with(aioclient_mock)
    await hass.config_entries.async_remove(entry.entry_id)
    await pass_time(hass, freezer, 7)

    assert aioclient_mock.call_count == 0
    assert hass.states.async_all("sensor") == []


async def test_uc_004_ac4_add_the_basin_again(
    hass: HomeAssistant,
    remove_basin: RemoveBasin,
    aioclient_mock: AiohttpClientMocker,
    entity_registry: er.EntityRegistry,
) -> None:
    """UC-004-AC4: it is not rejected as a duplicate and gets exactly one sensor."""
    answer_with(aioclient_mock)
    aioclient_mock.get(METADATA_URL, json=METADATA)
    entry = await set_up_basins(hass, "upperzurich")
    await remove_basin(entry, "upperzurich")

    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "basin"), context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"basin": "upperzurich"}
    )
    await hass.async_block_till_done(wait_background_tasks=True)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert [s.data["basin"] for s in entry.subentries.values()] == ["upperzurich"]
    [sensor] = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    assert sensor.entity_id == SENSOR
    assert sensor.unique_id == "upperzurich_water_temperature"
    assert get_state(hass).state != STATE_UNAVAILABLE


@pytest.mark.parametrize("first_retrieval", [True, False])
async def test_uc_004_ac5_remove_during_a_retrieval(
    hass: HomeAssistant,
    remove_basin: RemoveBasin,
    entity_registry: er.EntityRegistry,
    freezer: FrozenDateTimeFactory,
    first_retrieval: bool,
) -> None:
    """UC-004-AC5: the result is discarded, for the first and for later retrievals."""
    answer = asyncio.Event()
    if not first_retrieval:
        answer.set()
    requests: list[str] = []
    completed: list[str] = []

    async def wait_for_answer(_: object, basin: str) -> list[TimeStep]:
        requests.append(basin)
        if basin == "upperzurich":
            await answer.wait()
        completed.append(basin)
        return [TimeStep(START, 5.0)]

    with patch(GET_SERIES, wait_for_answer):
        entry = await set_up_basins(
            hass, "upperzurich", "aegeri", wait_for_retrieval=False
        )
        if not first_retrieval:
            await hass.async_block_till_done(wait_background_tasks=True)
            answer.clear()
            freezer.tick(timedelta(hours=3, seconds=2))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()
        # The retrieval has started, but has no answer yet.
        assert requests.count("upperzurich") == completed.count("upperzurich") + 1
        requests.clear()
        completed.clear()

        await remove_basin(entry, "upperzurich")
        answer.set()
        await pass_time(hass, freezer, 7)

    assert "upperzurich" not in requests
    assert "upperzurich" not in completed
    assert "aegeri" in completed
    assert hass.states.get(SENSOR) is None
    assert entity_registry.async_get(SENSOR) is None
    assert get_state(hass, OTHER_SENSOR).state != STATE_UNAVAILABLE


async def test_uc_004_ac6_remove_while_alplakes_is_unreachable(
    hass: HomeAssistant,
    remove_basin: RemoveBasin,
    aioclient_mock: AiohttpClientMocker,
    entity_registry: er.EntityRegistry,
) -> None:
    """UC-004-AC6: removal needs no answer, and the other basin is still bridged."""
    answer_with(aioclient_mock)
    entry = await set_up_basins(hass, "upperzurich", "aegeri")
    aioclient_mock.clear_requests()
    aioclient_mock.get(SERIES_URL, exc=TimeoutError())

    await remove_basin(entry, "upperzurich")

    assert [s.data["basin"] for s in entry.subentries.values()] == ["aegeri"]
    assert hass.states.get(SENSOR) is None
    assert entity_registry.async_get(SENSOR) is None
    other = get_state(hass, OTHER_SENSOR)
    assert other.state != STATE_UNAVAILABLE
    assert other.attributes["last_successful_retrieval"] == START
