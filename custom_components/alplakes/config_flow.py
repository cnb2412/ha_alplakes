"""Config flow for the Alplakes integration (UC-001)."""

from typing import Any, override

import probatio
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryData,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .basin_names import basin_name
from .client import AlplakesClient, AlplakesError
from .const import CONF_BASIN, DOMAIN, SUBENTRY_TYPE_BASIN


async def _async_basin_form(hass: HomeAssistant) -> dict[str, Any]:
    """Return the schema and errors of the form that offers the basins.

    If the basins cannot be retrieved, the form has no fields and shows an error.
    Submitting it tries again (FR-011).
    """
    try:
        basins = await AlplakesClient(hass).async_get_basins()
    except AlplakesError:
        return {
            "data_schema": probatio.Schema({}),
            "errors": {"base": "cannot_connect"},
        }

    options = [
        SelectOptionDict(value=basin, label=basin_name(basin)) for basin in basins
    ]
    options.sort(key=lambda option: option["label"])
    selector = SelectSelector(
        SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
    )
    return {
        "data_schema": probatio.Schema({probatio.Required(CONF_BASIN): selector}),
        "errors": {},
    }


class AlplakesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add the integration together with its first basin."""

    VERSION = 1

    @classmethod
    @callback
    @override
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the flow that adds further basins (ADR-001)."""
        return {SUBENTRY_TYPE_BASIN: BasinSubentryFlow}

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user select the first basin."""
        if user_input:
            basin = user_input[CONF_BASIN]
            return self.async_create_entry(
                title="Alplakes",
                data={},
                subentries=[
                    ConfigSubentryData(
                        data={CONF_BASIN: basin},
                        subentry_type=SUBENTRY_TYPE_BASIN,
                        title=basin_name(basin),
                        unique_id=basin,
                    )
                ],
            )
        return self.async_show_form(
            step_id="user", **await _async_basin_form(self.hass)
        )


class BasinSubentryFlow(ConfigSubentryFlow):
    """Add a further basin to the existing entry."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Let the user select a basin."""
        if user_input:
            basin = user_input[CONF_BASIN]
            return self.async_create_entry(
                title=basin_name(basin), data={CONF_BASIN: basin}, unique_id=basin
            )
        return self.async_show_form(
            step_id="user", **await _async_basin_form(self.hass)
        )
