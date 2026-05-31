import logging
from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, CONF_USERNAME, CONF_PASSWORD, CONF_USER_KEY
from .client import RepositClient, RepositAuthError

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema({
    vol.Required(CONF_USERNAME): str,
    vol.Required(CONF_PASSWORD): str,
})

class RepositConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Reposit."""

    VERSION = 1

    def __init__(self):
        self.username = None
        self.password = None
        self.account_data = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Handle the initial step."""
        errors = {}

        if user_input is not None:
            self.username = user_input[CONF_USERNAME]
            self.password = user_input[CONF_PASSWORD]
            
            session = async_get_clientsession(self.hass)
            client = RepositClient(self.username, self.password, session)

            try:
                await client.login()
                account_response = await client.get_account()
                if "userKey" in account_response:
                    self.account_data = account_response

                if not self.account_data or "userKey" not in self.account_data:
                    _LOGGER.error("Could not find userKey in account response: %s", account_response)
                    errors["base"] = "missing_user_key"
                else:
                    return await self.async_step_confirm()

            except RepositAuthError:
                errors["base"] = "invalid_auth"
            except Exception as e:
                _LOGGER.exception("Unexpected exception %s", e)
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None):
        """Handle the confirmation step."""
        if user_input is not None:
            return self.async_create_entry(
                title=self.account_data["userKey"],
                data={
                    CONF_USERNAME: self.username,
                    CONF_PASSWORD: self.password,
                    CONF_USER_KEY: self.account_data["userKey"]
                }
            )

        return self.async_show_form(
            step_id="confirm",
            description_placeholders={
                "given_name": self.account_data.get('given_name', 'Unknown'),
                "surname": self.account_data.get('surname', 'Unknown'),
                "user_key": self.account_data.get('userKey', 'Unknown')
            },
            data_schema=vol.Schema({}),
        )
