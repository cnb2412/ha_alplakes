"""Tests for the fair-use limits on model series requests (NFR-003, ADR-005).

The requests are counted where they leave the integration, at the HTTP session.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from aiohttp import ClientPayloadError
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.alplakes.client import (
    AlplakesClient,
    AlplakesRateLimitedError,
    AlplakesRequestRefusedError,
)

from .test_client import METADATA, METADATA_URL, SERIES, SERIES_URL, VERSION
from .test_sensor import set_up_basins

# Shortly after the series in the fixture was recorded.
START = datetime(2026, 12, 27, 12, 32, tzinfo=UTC)


def count_requests(aioclient_mock: AiohttpClientMocker, basin: str) -> int:
    """Return how many model series requests were sent for a basin."""
    return len(
        [call for call in aioclient_mock.mock_calls if f"/{basin}/" in call[1].path]
    )


def answer_with(aioclient_mock: AiohttpClientMocker, status: int = 200) -> None:
    """Replace the answer to model series requests, and forget earlier requests."""
    aioclient_mock.clear_requests()
    aioclient_mock.get(SERIES_URL, status=status, json=SERIES)


async def reload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Reload the entry, as adding or removing a basin does (ADR-001)."""
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_uc_002_ac5_requests_in_24_hours_of_normal_operation(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """UC-002-AC5, NFR-003, NFR-005, NFR-008: often enough, but not too often."""
    freezer.move_to(START)
    answer_with(aioclient_mock)
    await set_up_basins(hass, "upperzurich")

    request_times = [START]
    for _ in range(24 * 6):
        freezer.tick(timedelta(minutes=10))
        before = aioclient_mock.call_count
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
        request_times += [datetime.now(UTC)] * (aioclient_mock.call_count - before)

    assert len(request_times) == aioclient_mock.call_count
    assert len(request_times) <= 24
    gaps = [
        later - earlier
        for earlier, later in zip(
            request_times,
            [*request_times[1:], START + timedelta(hours=24)],
            strict=True,
        )
    ]
    assert max(gaps) <= timedelta(hours=6)
    assert {call[3]["User-Agent"] for call in aioclient_mock.mock_calls} == {
        f"ha-alplakes/{VERSION} (+https://github.com/cnb2412/ha_alplakes)"
    }


async def test_uc_005_ac3_at_most_24_requests_despite_reloads(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """UC-005-AC3, NFR-003: the history survives reloads and counts per basin."""
    freezer.move_to(START)
    answer_with(aioclient_mock)
    entry = await set_up_basins(hass, "aegeri", "upperzurich")

    for _ in range(30):
        freezer.tick(timedelta(minutes=1))
        await reload(hass, entry)

    assert count_requests(aioclient_mock, "aegeri") == 24
    assert count_requests(aioclient_mock, "upperzurich") == 24


async def test_uc_005_ac3_any_24_hour_window(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """UC-005-AC3, NFR-003: the window slides, it does not start over once a day."""
    client = AlplakesClient(hass)
    sent: list[datetime] = []
    answer_with(aioclient_mock)

    # One attempt every 20 minutes for 3 days.
    for attempt in range(3 * 24 * 3):
        now = START + attempt * timedelta(minutes=20)
        freezer.move_to(now)
        before = aioclient_mock.call_count
        try:
            await client.async_get_series("upperzurich")
        except AlplakesRequestRefusedError:
            assert aioclient_mock.call_count == before
        else:
            sent.append(now)

    assert len(sent) == aioclient_mock.call_count
    for start in sent:
        window = [time for time in sent if start <= time <= start + timedelta(hours=24)]
        assert len(window) <= 24
    # Requests are possible again as soon as old ones leave the window.
    assert len(sent) == 3 * 24


async def test_uc_005_ac3_no_request_within_1_hour_after_429(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """UC-005-AC3, UC-005 A1, NFR-003: the pause survives reloads."""
    freezer.move_to(START)
    answer_with(aioclient_mock, status=429)
    entry = await set_up_basins(hass, "upperzurich")
    assert aioclient_mock.call_count == 1

    answer_with(aioclient_mock)
    for minutes in (1, 30, 60):
        freezer.move_to(START + timedelta(minutes=minutes))
        await reload(hass, entry)
        assert aioclient_mock.call_count == 0

    freezer.move_to(START + timedelta(minutes=60, seconds=1))
    await reload(hass, entry)
    assert aioclient_mock.call_count == 1


async def test_uc_005_ac3_pause_applies_to_all_basins(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """UC-005-AC3: no further request for *any* model series."""
    freezer.move_to(START)
    client = AlplakesClient(hass)
    answer_with(aioclient_mock, status=429)
    with pytest.raises(AlplakesRateLimitedError):
        await client.async_get_series("aegeri")

    answer_with(aioclient_mock)
    with pytest.raises(AlplakesRequestRefusedError):
        await client.async_get_series("upperzurich")
    assert aioclient_mock.call_count == 0


async def test_uc_005_ac3_pause_starts_even_if_the_429_body_is_lost(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """UC-005-AC3, NFR-003: the status alone starts the pause."""
    freezer.move_to(START)
    client = AlplakesClient(hass)
    answer_with(aioclient_mock, status=429)
    with (
        patch.object(
            AiohttpClientMockResponse, "read", side_effect=ClientPayloadError()
        ),
        pytest.raises(AlplakesRateLimitedError),
    ):
        await client.async_get_series("upperzurich")

    with pytest.raises(AlplakesRequestRefusedError):
        await client.async_get_series("upperzurich")


async def test_adr_005_refused_request_is_a_failed_retrieval(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """ADR-005: the entry stays loaded and tries again at the next regular time."""
    freezer.move_to(START)
    answer_with(aioclient_mock, status=429)
    entry = await set_up_basins(hass, "upperzurich")
    answer_with(aioclient_mock)
    freezer.tick(timedelta(minutes=1))
    await reload(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    [coordinator] = entry.runtime_data.values()
    assert coordinator.last_update_success is False
    assert isinstance(coordinator.last_exception, UpdateFailed)
    assert isinstance(coordinator.last_exception.__cause__, AlplakesRequestRefusedError)

    freezer.tick(timedelta(hours=3, seconds=2))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert aioclient_mock.call_count == 1
    assert coordinator.last_update_success is True


async def test_nfr_003_basin_list_is_exempt(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """NFR-003, FR-011: basin list requests are neither limited nor counted."""
    freezer.move_to(START)
    client = AlplakesClient(hass)

    # A 429 for the basin list does not pause anything.
    aioclient_mock.get(METADATA_URL, status=429)
    for _ in range(30):
        with pytest.raises(AlplakesRateLimitedError):
            await client.async_get_basins()
    assert aioclient_mock.call_count == 30

    # The 30 requests do not count for a basin, and its 429 does not stop the list.
    answer_with(aioclient_mock, status=429)
    aioclient_mock.get(METADATA_URL, json=METADATA)
    with pytest.raises(AlplakesRateLimitedError):
        await client.async_get_series("upperzurich")
    assert await client.async_get_basins()
