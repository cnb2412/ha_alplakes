"""Tests for bridging an Alplakes outage (UC-005, ADR-006)."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.loader import DATA_CUSTOM_COMPONENTS
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_test_home_assistant,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.alplakes.client import (
    AlplakesBasinUnknownError,
    AlplakesError,
    AlplakesInvalidDataError,
    AlplakesRateLimitedError,
    AlplakesRequestRefusedError,
    AlplakesUnreachableError,
    TimeStep,
)

from .test_client import SERIES as RECORDED_SERIES
from .test_client import SERIES_URL, UNKNOWN_BASIN
from .test_sensor import GET_SERIES, NOW, SENSOR, get_state, series, set_up_basins

OFFLINE = AlplakesUnreachableError("offline")
# The time steps start at 10:00 on the day of NOW and reach 5 days ahead. The value of
# each time step is its index.
LONG_SERIES = series(*(float(index) for index in range(41)))


def expected_value(now: datetime) -> float:
    """Return the value of LONG_SERIES at the given time."""
    return float((now - LONG_SERIES[0].time) // timedelta(hours=3))


async def move_to(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, time: datetime
) -> None:
    """Let the time pass until the given time."""
    freezer.move_to(time)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.mark.parametrize(
    "error",
    [
        AlplakesUnreachableError("offline"),
        AlplakesRateLimitedError("429"),
        AlplakesBasinUnknownError("unknown"),
        AlplakesInvalidDataError("No time step up to the current time"),
        AlplakesRequestRefusedError("refused"),
    ],
    ids=lambda error: type(error).__name__,
)
async def test_uc_002_ac7_failed_retrieval_keeps_value_and_time(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, error: AlplakesError
) -> None:
    """UC-002-AC7, FR-008: every kind of failure keeps the sensor available."""
    freezer.move_to(NOW)
    with patch(GET_SERIES, AsyncMock(side_effect=[LONG_SERIES, error])) as get_series:
        await set_up_basins(hass, "upperzurich")
        # Still before 19:00, so the value is that of the 16:00 time step.
        await move_to(hass, freezer, NOW + timedelta(hours=3, seconds=2))

        assert get_series.await_count == 2
        state = get_state(hass)
        assert float(state.state) == 2.0
        assert state.attributes["last_successful_retrieval"] == NOW


async def test_uc_005_ac1_shows_current_values_for_47_hours(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """UC-005-AC1, FR-008: the value still follows the time steps in an outage."""
    freezer.move_to(NOW)
    with patch(GET_SERIES, AsyncMock(return_value=LONG_SERIES)) as get_series:
        await set_up_basins(hass, "upperzurich")
        get_series.side_effect = OFFLINE

        for hours in range(1, 48):
            now = NOW + timedelta(hours=hours)
            await move_to(hass, freezer, now)

            state = get_state(hass)
            assert float(state.state) == expected_value(now)
            assert state.attributes["last_successful_retrieval"] == NOW

    # The system kept trying.
    assert get_series.await_count > 10


async def test_uc_005_ac2_recovers_after_20_hours(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """UC-005-AC2: value and time come from the retrieval that succeeded."""
    freezer.move_to(NOW)
    with patch(GET_SERIES, AsyncMock(return_value=LONG_SERIES)) as get_series:
        entry = await set_up_basins(hass, "upperzurich")
        get_series.side_effect = OFFLINE
        await move_to(hass, freezer, NOW + timedelta(hours=17))
        assert get_state(hass).attributes["last_successful_retrieval"] == NOW

        recovered = NOW + timedelta(hours=20)
        freezer.move_to(recovered)
        get_series.side_effect = None
        get_series.return_value = [TimeStep(NOW, 99.0)]
        [coordinator] = entry.runtime_data.values()
        await coordinator.async_refresh()

    state = get_state(hass)
    assert float(state.state) == 99.0
    assert state.attributes["last_successful_retrieval"] == recovered


async def test_uc_005_ac4_basin_no_longer_offered(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """UC-005-AC4: the recorded answer for an unknown basin is bridged for 48 h."""
    # Shortly after the series in the fixture was recorded.
    start = datetime(2026, 12, 27, 12, 32, tzinfo=UTC)
    freezer.move_to(start)
    aioclient_mock.get(SERIES_URL, json=RECORDED_SERIES)
    entry = await set_up_basins(hass, "upperzurich")
    aioclient_mock.clear_requests()
    # The answer was recorded for another name.
    detail = UNKNOWN_BASIN["detail"].replace("doesnotexist", "upperzurich")
    aioclient_mock.get(SERIES_URL, status=400, json={"detail": detail})

    await move_to(hass, freezer, start + timedelta(hours=47))
    [coordinator] = entry.runtime_data.values()
    assert isinstance(coordinator.last_exception, UpdateFailed)
    assert isinstance(coordinator.last_exception.__cause__, AlplakesBasinUnknownError)
    state = get_state(hass)
    assert state.state != STATE_UNAVAILABLE
    assert state.attributes["last_successful_retrieval"] == start

    await move_to(hass, freezer, start + timedelta(hours=48))
    assert get_state(hass).state == STATE_UNAVAILABLE


async def test_uc_005_ac5_unavailable_after_48_hours_until_recovery(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """UC-005-AC5, FR-008: the limit holds to the second, without a retrieval then."""
    freezer.move_to(NOW)
    limit = NOW + timedelta(hours=48)
    with patch(GET_SERIES, AsyncMock(return_value=LONG_SERIES)) as get_series:
        await set_up_basins(hass, "upperzurich")
        get_series.side_effect = OFFLINE

        await move_to(hass, freezer, limit - timedelta(seconds=1))
        assert float(get_state(hass).state) == expected_value(limit)
        attempts = get_series.await_count

        await move_to(hass, freezer, limit)
        assert get_state(hass).state == STATE_UNAVAILABLE
        assert get_series.await_count == attempts

        # It does not come back at a later time step of the old series.
        await move_to(hass, freezer, limit + timedelta(hours=2))
        assert get_state(hass).state == STATE_UNAVAILABLE

        get_series.side_effect = None
        recovered = limit + timedelta(hours=4)
        await move_to(hass, freezer, recovered)

    state = get_state(hass)
    assert float(state.state) == expected_value(recovered)
    assert state.attributes["last_successful_retrieval"] == recovered


async def test_uc_005_ac5_limit_holds_after_the_last_time_step(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """UC-005-AC5: a series that ends early does not change the 48-hour limit."""
    freezer.move_to(NOW)
    with patch(GET_SERIES, AsyncMock(side_effect=[series(5.0, 6.0), *[OFFLINE] * 30])):
        await set_up_basins(hass, "upperzurich")
        await move_to(hass, freezer, NOW + timedelta(hours=47, minutes=59))
        assert float(get_state(hass).state) == 6.0
        await move_to(hass, freezer, NOW + timedelta(hours=48))
        assert get_state(hass).state == STATE_UNAVAILABLE


async def test_uc_005_ac6_no_value_after_a_restart_until_first_success(
    hass: HomeAssistant, hass_storage: dict[str, object], freezer: FrozenDateTimeFactory
) -> None:
    """UC-005-AC6, FR-015: a series from before the restart is not used."""
    freezer.move_to(NOW)
    with patch(GET_SERIES, AsyncMock(return_value=LONG_SERIES)):
        entry = await set_up_basins(hass, "upperzurich")
        assert float(get_state(hass).state) == 1.0
    assert await hass.config_entries.async_unload(entry.entry_id)

    # A restart gives a new Home Assistant object with the same storage.
    async with async_test_home_assistant() as restarted:
        restarted.data.pop(DATA_CUSTOM_COMPONENTS)
        with patch(GET_SERIES, AsyncMock(side_effect=OFFLINE)) as get_series:
            entry = await set_up_basins(restarted, "upperzurich")
            assert get_state(restarted).state == STATE_UNAVAILABLE

            get_series.side_effect = None
            get_series.return_value = LONG_SERIES
            await move_to(restarted, freezer, NOW + timedelta(hours=3, seconds=2))
            assert float(get_state(restarted).state) == 2.0
        assert await restarted.config_entries.async_unload(entry.entry_id)
        await restarted.async_stop(force=True)


async def test_uc_003_ac4_unavailable_sensor_keeps_its_identity(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """UC-003-AC4: no value while unavailable, then the same sensor shows values."""
    freezer.move_to(NOW)
    with patch(GET_SERIES, AsyncMock(return_value=LONG_SERIES)) as get_series:
        await set_up_basins(hass, "upperzurich")
        before = entity_registry.async_get(SENSOR)
        get_series.side_effect = OFFLINE

        await move_to(hass, freezer, NOW + timedelta(hours=48))
        state = get_state(hass)
        assert state.state == STATE_UNAVAILABLE
        assert "last_successful_retrieval" not in state.attributes
        assert entity_registry.async_get(SENSOR) == before

        get_series.side_effect = None
        recovered = NOW + timedelta(hours=52)
        await move_to(hass, freezer, recovered)

    assert entity_registry.async_get(SENSOR) == before
    assert float(get_state(hass).state) == expected_value(recovered)


async def test_fr_008_series_survives_an_entry_reload(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """FR-008: adding or removing another basin does not end the bridging."""
    freezer.move_to(NOW)
    with patch(GET_SERIES, AsyncMock(return_value=LONG_SERIES)) as get_series:
        entry = await set_up_basins(hass, "upperzurich")
        get_series.side_effect = OFFLINE

        freezer.move_to(NOW + timedelta(hours=1))
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        state = get_state(hass)
        assert float(state.state) == 1.0
        assert state.attributes["last_successful_retrieval"] == NOW

        # The value still follows the time steps, and the limit still counts from the
        # last success, not from the reload.
        await move_to(hass, freezer, datetime(2027, 1, 1, 16, tzinfo=UTC))
        assert float(get_state(hass).state) == 2.0
        await move_to(hass, freezer, NOW + timedelta(hours=48))
        assert get_state(hass).state == STATE_UNAVAILABLE


async def test_fr_015_removed_basin_starts_without_a_value(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """FR-015, UC-004 A1: a basin that is added again does not show an old series."""
    freezer.move_to(NOW)
    with patch(GET_SERIES, AsyncMock(return_value=LONG_SERIES)) as get_series:
        entry = await set_up_basins(hass, "upperzurich")
        [subentry] = entry.subentries.values()
        get_series.side_effect = OFFLINE

        hass.config_entries.async_remove_subentry(entry, subentry.subentry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        hass.config_entries.async_add_subentry(entry, subentry)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert get_state(hass).state == STATE_UNAVAILABLE

        # The same holds if the whole integration is removed and added again.
        get_series.side_effect = None
        await move_to(hass, freezer, NOW + timedelta(hours=3, seconds=2))
        assert get_state(hass).state != STATE_UNAVAILABLE
        get_series.side_effect = OFFLINE
        await hass.config_entries.async_remove(entry.entry_id)
        await set_up_basins(hass, "upperzurich")
        assert get_state(hass).state == STATE_UNAVAILABLE
