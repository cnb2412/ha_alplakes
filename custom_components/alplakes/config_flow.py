"""Config flow for the Alplakes integration."""

from homeassistant.config_entries import ConfigFlow

from .const import DOMAIN


class AlplakesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the setup dialog; its steps follow in STEP-04."""

    VERSION = 1
