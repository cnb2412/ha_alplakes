"""Tests for selecting the current value and for the retrieval interval."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.alplakes.client import TimeStep
from custom_components.alplakes.coordinator import current_temperature, next_time_step

from .test_sensor import GET_SERIES, set_up_basins

SERIES = [
    TimeStep(datetime(2027, 1, 1, 10, tzinfo=UTC), 5.0),
    TimeStep(datetime(2027, 1, 1, 13, tzinfo=UTC), 6.0),
    TimeStep(datetime(2027, 1, 1, 16, tzinfo=UTC), 7.0),
]


@pytest.mark.parametrize(
    ("hour", "minute", "expected"),
    [
        (9, 59, None),
        (10, 0, 5.0),
        (12, 59, 5.0),
        (13, 0, 6.0),
        (14, 30, 6.0),
        (23, 0, 7.0),
    ],
)
def test_uc_002_ac1_latest_time_step_not_later_than_now(
    hour: int, minute: int, expected: float | None
) -> None:
    """UC-002-AC1, FR-004: never a value from a later time step."""
    now = datetime(2027, 1, 1, hour, minute, tzinfo=UTC)

    assert current_temperature(SERIES, now) == expected
    # The result does not depend on the order in which Alplakes sends the time steps.
    assert current_temperature(SERIES[::-1], now) == expected


@pytest.mark.parametrize(
    ("hour", "minute", "expected_hour"),
    [(9, 59, 10), (10, 0, 13), (14, 30, 16), (15, 59, 16), (16, 0, None)],
)
def test_uc_002_ac4_next_time_step_is_later_than_now(
    hour: int, minute: int, expected_hour: int | None
) -> None:
    """UC-002-AC4, FR-004: the earliest later time step, or none after the last."""
    now = datetime(2027, 1, 1, hour, minute, tzinfo=UTC)
    expected = (
        None
        if expected_hour is None
        else datetime(2027, 1, 1, expected_hour, tzinfo=UTC)
    )

    assert next_time_step(SERIES, now) == expected
    assert next_time_step(SERIES[::-1], now) == expected


async def test_nfr_008_series_is_retrieved_every_3_hours(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """NFR-008, ADR-005: one retrieval at the start, then one every 3 hours."""
    freezer.move_to("2027-01-01T14:30:00+00:00")
    with patch(GET_SERIES, AsyncMock(return_value=SERIES)) as get_series:
        await set_up_basins(hass, "upperzurich")
        assert get_series.await_count == 1

        for count in (2, 3):
            freezer.tick(timedelta(hours=2, minutes=59))
            async_fire_time_changed(hass)
            await hass.async_block_till_done(wait_background_tasks=True)
            assert get_series.await_count == count - 1

            # Home Assistant may add up to a second to the interval.
            freezer.tick(timedelta(minutes=1, seconds=2))
            async_fire_time_changed(hass)
            await hass.async_block_till_done(wait_background_tasks=True)
            assert get_series.await_count == count
