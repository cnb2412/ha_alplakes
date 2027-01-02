"""Tests for adding basins through the UI (UC-001)."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from aiohttp import ClientConnectionError
from homeassistant.config_entries import SOURCE_USER, ConfigEntry, ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.alplakes.client import AlplakesUnreachableError

METADATA = json.loads((Path(__file__).parent / "fixtures/metadata.json").read_text())
METADATA_URL = "https://alplakes-api.eawag.ch/simulations/1d/metadata"

FAILURES = pytest.mark.parametrize(
    "failure",
    [
        {"exc": ClientConnectionError()},
        {"status": 500},
        {"status": 429},
        {"text": "no json"},
    ],
    ids=["no_connection", "server_error", "rate_limited", "invalid_data"],
)


@pytest.fixture(autouse=True)
def no_series() -> Iterator[None]:
    """Let the retrieval that follows adding a basin fail; it is not tested here."""
    with patch(
        "custom_components.alplakes.client.AlplakesClient.async_get_series",
        side_effect=AlplakesUnreachableError("offline"),
    ):
        yield


async def start_entry_flow(hass: HomeAssistant) -> Any:
    """Start adding the integration."""
    return await hass.config_entries.flow.async_init(
        "alplakes", context={"source": SOURCE_USER}
    )


async def start_subentry_flow(hass: HomeAssistant, entry: ConfigEntry) -> Any:
    """Start adding a basin to the existing entry."""
    return await hass.config_entries.subentries.async_init(
        (entry.entry_id, "basin"), context={"source": SOURCE_USER}
    )


async def add_first_basin(hass: HomeAssistant, basin: str) -> ConfigEntry:
    """Add the integration together with its first basin."""
    result = await start_entry_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"basin": basin}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry: ConfigEntry = result["result"]
    return entry


def offered_basins(result: Any) -> list[tuple[str, str]]:
    """Return the identifiers and labels a form offers for selection."""
    selector = result["data_schema"].schema["basin"]
    return [(o["value"], o["label"]) for o in selector.config["options"]]


async def test_uc_001_ac1_add_integration_with_first_basin(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """UC-001-AC1, FR-001, FR-003: one configured basin and one sensor in °C."""
    aioclient_mock.get(METADATA_URL, json=METADATA)

    result = await start_entry_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert not result["errors"]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"basin": "upperzurich"}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    [entry] = hass.config_entries.async_entries("alplakes")
    assert entry.title == "Alplakes"
    assert entry.state is ConfigEntryState.LOADED
    [subentry] = entry.subentries.values()
    assert subentry.subentry_type == "basin"
    assert subentry.data == {"basin": "upperzurich"}
    assert subentry.title == "Lake Zurich – Upper Lake"
    [state] = hass.states.async_all()
    assert state.domain == "sensor"
    assert state.attributes["unit_of_measurement"] == UnitOfTemperature.CELSIUS
    # The list is requested once, not again when the selection is submitted.
    assert aioclient_mock.call_count == 1


async def test_uc_001_ac5_add_further_basin(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    entity_registry: er.EntityRegistry,
) -> None:
    """UC-001-AC5: a second basin gets its own sensor, the first is unchanged."""
    aioclient_mock.get(METADATA_URL, json=METADATA)
    entry = await add_first_basin(hass, "aegeri")
    [first] = er.async_entries_for_config_entry(entity_registry, entry.entry_id)

    result = await start_subentry_flow(hass, entry)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"basin": "upperzurich"}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert hass.config_entries.async_entries("alplakes") == [entry]
    assert [s.data["basin"] for s in entry.subentries.values()] == [
        "aegeri",
        "upperzurich",
    ]
    sensors = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    assert len(sensors) == 2
    assert {s.config_subentry_id for s in sensors} == set(entry.subentries)
    unchanged = entity_registry.async_get(first.entity_id)
    assert unchanged is not None
    assert unchanged.id == first.id
    assert unchanged.unique_id == first.unique_id
    assert unchanged.config_subentry_id == first.config_subentry_id
    for sensor in sensors:
        state = hass.states.get(sensor.entity_id)
        assert state is not None
        assert state.state == STATE_UNAVAILABLE


async def test_uc_001_ac2_ac6_basins_are_named_and_selectable(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """UC-001-AC2, UC-001-AC6, FR-012: basin names, no research variants."""
    metadata = [{"model": "simstrat", "lakes": [*METADATA[0]["lakes"]]}]
    metadata[0]["lakes"].append({"name": "new_lake"})
    aioclient_mock.get(METADATA_URL, json=metadata)

    entry_form = await start_entry_flow(hass)
    entry = await add_first_basin(hass, "new_lake")
    subentry_form = await start_subentry_flow(hass, entry)

    for form in (entry_form, subentry_form):
        assert offered_basins(form) == [
            ("aegeri", "Lake Aegeri"),
            ("lucerneurnersee", "Lake Lucerne – Urnersee"),
            ("upperzurich", "Lake Zurich – Upper Lake"),
            ("new_lake", "New Lake"),
        ]
    [subentry] = entry.subentries.values()
    assert subentry.title == "New Lake"


@FAILURES
async def test_uc_001_ac7_ac8_first_basin_while_alplakes_is_unreachable(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, failure: dict[str, Any]
) -> None:
    """UC-001-AC7, UC-001-AC8, FR-011: error, nothing created, retry works."""
    aioclient_mock.get(METADATA_URL, **failure)

    result = await start_entry_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}

    # Still unreachable: the error stays and another try is possible.
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert hass.config_entries.async_entries("alplakes") == []

    aioclient_mock.clear_requests()
    aioclient_mock.get(METADATA_URL, json=METADATA)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.FORM
    assert not result["errors"]
    assert len(offered_basins(result)) == 3


@FAILURES
async def test_uc_001_ac7_ac8_further_basin_while_alplakes_is_unreachable(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, failure: dict[str, Any]
) -> None:
    """UC-001-AC7, UC-001-AC8, FR-011: the same when adding to the entry."""
    aioclient_mock.get(METADATA_URL, json=METADATA)
    entry = await add_first_basin(hass, "aegeri")
    aioclient_mock.clear_requests()
    aioclient_mock.get(METADATA_URL, **failure)

    result = await start_subentry_flow(hass, entry)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert len(entry.subentries) == 1

    aioclient_mock.clear_requests()
    aioclient_mock.get(METADATA_URL, json=METADATA)
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.FORM
    assert not result["errors"]
    assert len(offered_basins(result)) == 3


def test_uc_001_ac7_message_says_alplakes_is_unreachable() -> None:
    """UC-001-AC7: both dialogs have the text for the error."""
    path = Path(__file__).parents[1] / "custom_components/alplakes/translations/en.json"
    texts = json.loads(path.read_text())

    for flow in (texts["config"], texts["config_subentries"]["basin"]):
        assert "Alplakes is unreachable" in flow["error"]["cannot_connect"]


async def test_uc_001_ac9_reject_basin_that_is_already_configured(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    entity_registry: er.EntityRegistry,
) -> None:
    """UC-001-AC9, FR-006: no second configured basin or sensor is created."""
    aioclient_mock.get(METADATA_URL, json=METADATA)
    entry = await add_first_basin(hass, "upperzurich")
    subentries = dict(entry.subentries)

    result = await start_subentry_flow(hass, entry)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"basin": "upperzurich"}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert dict(entry.subentries) == subentries
    sensors = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    assert len(sensors) == 1


def test_uc_001_ac9_message_says_basin_is_already_configured() -> None:
    """UC-001-AC9: the dialog has the text for the rejection."""
    path = Path(__file__).parents[1] / "custom_components/alplakes/translations/en.json"
    texts = json.loads(path.read_text())

    abort = texts["config_subentries"]["basin"].get("abort", {})
    assert "basin is already configured" in abort.get("already_configured", "")


async def test_fr_006_integration_cannot_be_added_twice(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """FR-006, ADR-001: there is only one Alplakes config entry."""
    aioclient_mock.get(METADATA_URL, json=METADATA)
    entry = await add_first_basin(hass, "aegeri")

    result = await start_entry_flow(hass)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"
    assert hass.config_entries.async_entries("alplakes") == [entry]


async def test_fr_006_parallel_dialogs_create_one_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """FR-006, ADR-001: a dialog that was already open cannot add a second entry."""
    aioclient_mock.get(METADATA_URL, json=METADATA)
    await start_entry_flow(hass)

    entry = await add_first_basin(hass, "aegeri")

    assert hass.config_entries.flow.async_progress_by_handler("alplakes") == []
    assert hass.config_entries.async_entries("alplakes") == [entry]
