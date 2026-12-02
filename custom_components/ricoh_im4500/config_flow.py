"""UI configuration for SNMPv2c or SNMPv3 (read-only)."""

from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT

from .const import (
    CONF_AUTH_KEY, CONF_AUTH_PROTOCOL, CONF_COMMUNITY, CONF_CONTEXT_NAME, CONF_POLL_INTERVAL,
    CONF_PRIV_KEY, CONF_SNMP_VERSION, CONF_USERNAME, DEFAULT_CONTEXT_NAME, DEFAULT_INTERVAL,
    DEFAULT_PORT, DOMAIN, SNMP_V2C, SNMP_V3,
)
from .snmp_client import RicohSnmpClient, RicohSnmpError

_LOGGER = logging.getLogger(__name__)


class RicohConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        return RicohOptionsFlow()

    def __init__(self) -> None:
        self._input: dict = {}

    async def async_step_user(self, user_input: dict | None = None):
        if user_input is not None:
            self._input = dict(user_input)
            return await self.async_step_v3() if user_input[CONF_SNMP_VERSION] == SNMP_V3 else await self.async_step_v2c()
        schema = vol.Schema({
            vol.Required(CONF_HOST): str,
            vol.Optional(CONF_PORT, default=DEFAULT_PORT): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            vol.Required(CONF_SNMP_VERSION, default=SNMP_V2C): vol.In([SNMP_V2C, SNMP_V3]),
            vol.Optional(CONF_POLL_INTERVAL, default=DEFAULT_INTERVAL): vol.All(vol.Coerce(int), vol.Range(min=60, max=86400)),
        })
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_v2c(self, user_input: dict | None = None):
        if user_input is not None:
            return await self._async_finish({**self._input, **user_input})
        return self.async_show_form(step_id="v2c", data_schema=vol.Schema({
            vol.Required(CONF_COMMUNITY, default="public"): str,
        }))

    async def async_step_v3(self, user_input: dict | None = None):
        if user_input is not None:
            return await self._async_finish({**self._input, **user_input})
        # SNMPv3 authPriv only: avoid exposing usage counters as cleartext.
        return self.async_show_form(step_id="v3", data_schema=vol.Schema({
            vol.Required(CONF_USERNAME): str,
            vol.Required(CONF_AUTH_PROTOCOL, default="SHA256"): vol.In(["SHA256", "SHA1"]),
            vol.Required(CONF_AUTH_KEY): str,
            vol.Required(CONF_PRIV_KEY): str,
            vol.Optional(CONF_CONTEXT_NAME, default=DEFAULT_CONTEXT_NAME): str,
        }))

    async def _async_finish(self, data: dict):
        host = data[CONF_HOST].strip()
        if not host:
            return self.async_abort(reason="invalid_host")
        data[CONF_HOST] = host
        await self.async_set_unique_id(f"{host.lower()}:{data.get(CONF_PORT, DEFAULT_PORT)}")
        self._abort_if_unique_id_configured()
        client = RicohSnmpClient(data)
        try:
            await client.async_probe()
        except Exception as exc:
            # Do not log authentication/privacy passwords.
            _LOGGER.warning("SNMP probe %s:%s failed (%s): %s", host, data.get(CONF_PORT, DEFAULT_PORT),
                            type(exc).__name__, exc)
            step_id = "v3" if data[CONF_SNMP_VERSION] == SNMP_V3 else "v2c"
            error_code = exc.code if isinstance(exc, RicohSnmpError) else "snmp_error"
            return self.async_show_form(
                step_id=step_id,
                data_schema=self._credential_schema(data),
                errors={"base": error_code},
            )
        finally:
            await client.async_close()
        return self.async_create_entry(title=f"Ricoh SNMP ({host})", data=data)

    def _credential_schema(self, data: dict):
        if data[CONF_SNMP_VERSION] == SNMP_V3:
            return vol.Schema({
                vol.Required(CONF_USERNAME, default=data.get(CONF_USERNAME, "")): str,
                vol.Required(CONF_AUTH_PROTOCOL, default=data.get(CONF_AUTH_PROTOCOL, "SHA256")): vol.In(["SHA256", "SHA1"]),
                vol.Required(CONF_AUTH_KEY): str,
                vol.Required(CONF_PRIV_KEY): str,
                vol.Optional(CONF_CONTEXT_NAME, default=data.get(CONF_CONTEXT_NAME, DEFAULT_CONTEXT_NAME)): str,
            })
        return vol.Schema({
            vol.Required(CONF_COMMUNITY, default=data.get(CONF_COMMUNITY, "public")): str,
        })


class RicohOptionsFlow(config_entries.OptionsFlow):
    """Poll interval from the standard integration options dialog."""

    async def async_step_init(self, user_input: dict | None = None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        current = self.config_entry.options.get(
            CONF_POLL_INTERVAL, self.config_entry.data.get(CONF_POLL_INTERVAL, DEFAULT_INTERVAL)
        )
        return self.async_show_form(step_id="init", data_schema=vol.Schema({
            vol.Required(CONF_POLL_INTERVAL, default=current): vol.All(
                vol.Coerce(int), vol.Range(min=60, max=86400)
            ),
        }))
