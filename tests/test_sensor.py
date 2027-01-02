"""Tests for the water temperature sensor."""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState, ConfigSubentryData
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.alplakes.basin_names import basin_name
from custom_components.alplakes.client import AlplakesUnreachableError, TimeStep

GET_SERIES = "custom_components.alplakes.client.AlplakesClient.async_get_series"
SENSOR = "sensor.lake_zurich_upper_lake_water_temperature"
ATTRIBUTION = "Data: Alplakes, Eawag (CC BY 4.0)"
NOW = datetime(2027, 1, 1, 14, 30, tzinfo=UTC)


def series(*temperatures: float) -> list[TimeStep]:
    """Return a model series that starts at 10:00 and has a step every 3 hours."""
    start = datetime(2027, 1, 1, 10, tzinfo=UTC)
    return [
        TimeStep(start + index * timedelta(hours=3), temperature)
        for index, temperature in enumerate(temperatures)
    ]


async def set_up_basins(
    hass: HomeAssistant,
    *basins: str,
    title: str | None = None,
    wait_for_retrieval: bool = True,
) -> MockConfigEntry:
    """Set up an entry with the given configured basins."""
    entry = MockConfigEntry(
        domain="alplakes",
        title="Alplakes",
        subentries_data=[
            ConfigSubentryData(
                data={"basin": basin},
                subentry_type="basin",
                title=title or basin_name(basin),
                unique_id=basin,
            )
            for basin in basins
        ],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=wait_for_retrieval)
    return entry


def get_state(hass: HomeAssistant, entity_id: str = SENSOR) -> State:
    """Return the state of a sensor that must exist."""
    state = hass.states.get(entity_id)
    assert state is not None
    return state


async def test_uc_001_ac3_sensor_is_unavailable_before_first_retrieval(
    hass: HomeAssistant,
) -> None:
    """UC-001-AC3, FR-015: no value before a retrieval succeeded."""
    answer = asyncio.Event()

    async def wait_for_answer(*_: object) -> list[TimeStep]:
        await answer.wait()
        return series(5.0)

    with patch(GET_SERIES, wait_for_answer):
        # The setup does not wait for Alplakes.
        entry = await set_up_basins(hass, "upperzurich", wait_for_retrieval=False)
        assert entry.state is ConfigEntryState.LOADED

        state = get_state(hass)
        assert state.state == STATE_UNAVAILABLE
        assert state.name == "Lake Zurich – Upper Lake Water temperature"
        assert state.attributes["device_class"] == "temperature"

        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_uc_002_ac1_shows_latest_time_step_not_later_than_now(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """UC-002-AC1, FR-004: at 14:30 the sensor shows the 13:00 value in °C."""
    freezer.move_to(NOW)
    with patch(GET_SERIES, AsyncMock(return_value=series(5.0, 6.0, 7.0))):
        await set_up_basins(hass, "upperzurich")

    state = get_state(hass)
    assert float(state.state) == 6.0
    assert state.attributes["unit_of_measurement"] == "°C"


async def test_uc_002_ac2_shows_time_of_last_successful_retrieval(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """UC-002-AC2, FR-005: the time is when the data arrived."""
    freezer.move_to(NOW)

    async def slow_answer(*_: object) -> list[TimeStep]:
        freezer.tick(timedelta(seconds=9))
        return series(5.0, 6.0)

    with patch(GET_SERIES, slow_answer):
        await set_up_basins(hass, "upperzurich")

    assert get_state(hass).attributes["last_successful_retrieval"] == NOW + timedelta(
        seconds=9
    )


async def test_uc_002_ac3_carries_the_attribution(hass: HomeAssistant) -> None:
    """UC-002-AC3, FR-010: with a value and while unavailable."""
    with patch(
        GET_SERIES,
        AsyncMock(side_effect=[series(5.0), AlplakesUnreachableError("offline")]),
    ):
        await set_up_basins(hass, "upperzurich", "aegeri")

    states = hass.states.async_all("sensor")
    assert len(states) == 2
    assert len([s for s in states if s.state == STATE_UNAVAILABLE]) == 1
    for state in states:
        assert state.attributes["attribution"] == ATTRIBUTION


async def test_uc_002_ac4_advances_to_the_next_time_step(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """UC-002-AC4, FR-004: at 16:00 the value changes without a new retrieval."""
    freezer.move_to(NOW)
    with patch(GET_SERIES, AsyncMock(return_value=series(5.0, 6.0, 7.0))) as get_series:
        await set_up_basins(hass, "upperzurich")

        for time, expected in (
            (datetime(2027, 1, 1, 15, 59, 59, tzinfo=UTC), 6.0),
            (datetime(2027, 1, 1, 16, tzinfo=UTC), 7.0),
        ):
            freezer.move_to(time)
            async_fire_time_changed(hass)
            await hass.async_block_till_done(wait_background_tasks=True)

            state = get_state(hass)
            assert float(state.state) == expected
            assert state.attributes["last_successful_retrieval"] == NOW

    assert get_series.await_count == 1


async def test_uc_002_ac4_advances_at_every_time_step(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """UC-002-AC4, FR-004: several time steps pass between two retrievals."""
    freezer.move_to(NOW)
    hourly = [
        TimeStep(datetime(2027, 1, 1, hour, tzinfo=UTC), float(hour))
        for hour in (14, 15, 16)
    ]
    with patch(GET_SERIES, AsyncMock(return_value=hourly)) as get_series:
        await set_up_basins(hass, "upperzurich")
        assert float(get_state(hass).state) == 14.0

        for hour in (15, 16):
            freezer.move_to(datetime(2027, 1, 1, hour, tzinfo=UTC))
            async_fire_time_changed(hass)
            await hass.async_block_till_done(wait_background_tasks=True)
            assert float(get_state(hass).state) == float(hour)

    assert get_series.await_count == 1


async def test_adr_006_unload_stops_the_time_step_timer(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """ADR-006: a removed sensor does not write its state at the next time step."""
    freezer.move_to(NOW)
    with patch(GET_SERIES, AsyncMock(return_value=series(5.0, 6.0, 7.0))):
        entry = await set_up_basins(hass, "upperzurich")
        assert await hass.config_entries.async_unload(entry.entry_id)

        with patch(
            "custom_components.alplakes.sensor.WaterTemperatureSensor"
            ".async_write_ha_state"
        ) as write_state:
            freezer.move_to(datetime(2027, 1, 1, 16, tzinfo=UTC))
            async_fire_time_changed(hass)
            await hass.async_block_till_done(wait_background_tasks=True)

    write_state.assert_not_called()


async def test_uc_002_ac6_new_retrieval_replaces_value_and_time(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """UC-002-AC6: value and time come from the new retrieval."""
    freezer.move_to(NOW)
    with patch(
        GET_SERIES,
        AsyncMock(side_effect=[series(5.0, 6.0, 7.0), series(5.0, 6.0, 8.0)]),
    ):
        await set_up_basins(hass, "upperzurich")
        later = NOW + timedelta(hours=3, seconds=2)
        freezer.move_to(later)
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    state = get_state(hass)
    assert float(state.state) == 8.0
    assert state.attributes["last_successful_retrieval"] == later


async def test_adr_005_failing_basin_does_not_affect_others(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """ADR-001, ADR-005: each basin is retrieved on its own."""
    freezer.move_to(NOW)

    async def answer(_: object, basin: str) -> list[TimeStep]:
        if basin == "aegeri":
            raise AlplakesUnreachableError("offline")
        return series(5.0, 6.0)

    with patch(GET_SERIES, answer):
        entry = await set_up_basins(hass, "aegeri", "upperzurich")

    assert entry.state is ConfigEntryState.LOADED
    aegeri = get_state(hass, "sensor.lake_aegeri_water_temperature")
    assert aegeri.state == STATE_UNAVAILABLE
    assert float(get_state(hass).state) == 6.0


async def test_uc_003_ac1_identity_survives_a_restart(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """UC-003-AC1, FR-009: setting up the same entry again keeps the sensor."""
    with patch(GET_SERIES, AsyncMock(return_value=series(5.0))):
        entry = await set_up_basins(hass, "upperzurich")
        before = entity_registry.async_get(SENSOR)
        assert before is not None

        assert await hass.config_entries.async_unload(entry.entry_id)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)

    [after] = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    assert (after.id, after.entity_id, after.unique_id) == (
        before.id,
        before.entity_id,
        before.unique_id,
    )
    assert float(get_state(hass).state) == 5.0


async def test_uc_003_ac2_identity_survives_an_update(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """UC-003-AC2, FR-009: a sensor registered by an older version is used again.

    The identity is written out here, so that changing it in the code fails the test.
    """
    registered = entity_registry.async_get_or_create(
        "sensor",
        "alplakes",
        "upperzurich_water_temperature",
        suggested_object_id="my_swimming_spot",
    )

    with patch(GET_SERIES, AsyncMock(return_value=series(5.0))):
        entry = await set_up_basins(hass, "upperzurich")

    [sensor] = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    assert sensor.id == registered.id
    assert sensor.entity_id == "sensor.my_swimming_spot"
    assert float(get_state(hass, "sensor.my_swimming_spot").state) == 5.0


async def test_adr_002_identity_does_not_depend_on_the_basin_name(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """ADR-002, FR-009 (partly): identity comes from the basin identifier."""
    with (
        patch(GET_SERIES, AsyncMock(return_value=series(5.0))),
        patch(
            "custom_components.alplakes.sensor.basin_name", return_value="Another name"
        ),
    ):
        entry = await set_up_basins(hass, "upperzurich")

    [sensor] = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    assert sensor.unique_id == "upperzurich_water_temperature"
    assert sensor.config_subentry_id == next(iter(entry.subentries))
    assert sensor.device_id is not None
    device = device_registry.async_get(sensor.device_id)
    assert device is not None
    assert device.identifiers == {("alplakes", "upperzurich")}
    assert device.name == "Another name"
