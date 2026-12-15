"""Config flow for Yale Connect."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any
import uuid

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import probatio

from .api import YaleConnectAuthError, YaleConnectClient, YaleConnectError
from .const import CONF_INSTALLATION_ID, DOMAIN

_LOGGER = logging.getLogger(__name__)

SCHEMA = probatio.Schema(
    {probatio.Required(CONF_EMAIL): str, probatio.Required(CONF_PASSWORD): str}
)


class YaleConnectConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _try_login(self, email: str, password: str, installation_id: str) -> str | None:
        """Return an error key, or None on success."""
        client = YaleConnectClient(
            async_get_clientsession(self.hass), email, password, installation_id
        )
        try:
            await client.login()
        except YaleConnectAuthError:
            return "invalid_auth"
        except YaleConnectError:
            _LOGGER.exception("Cannot connect to Yale Connect")
            return "cannot_connect"
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            email = user_input[CONF_EMAIL].strip().lower()
            await self.async_set_unique_id(email)
            self._abort_if_unique_id_configured()
            installation_id = str(uuid.uuid4())
            error = await self._try_login(email, user_input[CONF_PASSWORD], installation_id)
            if error is None:
                return self.async_create_entry(
                    title=email,
                    data={
                        CONF_EMAIL: email,
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                        CONF_INSTALLATION_ID: installation_id,
                    },
                )
            errors["base"] = error
        return self.async_show_form(step_id="user", data_schema=SCHEMA, errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await self._try_login(
                entry.data[CONF_EMAIL], user_input[CONF_PASSWORD], entry.data[CONF_INSTALLATION_ID]
            )
            if error is None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]}
                )
            errors["base"] = error
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=probatio.Schema({probatio.Required(CONF_PASSWORD): str}),
            errors=errors,
        )
