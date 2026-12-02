"""Ricoh IM C4500 local SNMP integration and bundled Lovelace card.

Keep boot fast: neither the first full Ricoh MIB walk nor optional UI resource
registration is awaited by config entry setup. SNMP queries are asynchronous.
"""
from __future__ import annotations

import logging
from pathlib import Path
import voluptuous as vol

from homeassistant.const import CONF_HOST
from homeassistant.exceptions import ServiceValidationError

from .quota import QuotaManager

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .coordinator import RicohCoordinator
from .snmp_client import RicohSnmpClient

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]
_CARD_URL = "/ricoh-im-c4500/ricoh-im-c4500-card.js"
_CARD_RESOURCE = f"{_CARD_URL}?v=0.3.1"


async def _async_register_card_resource(hass: HomeAssistant) -> None:
    """Idempotently register a module resource in Lovelace storage mode.

    Important: load storage before reading/writing; otherwise older HA
    versions could overwrite unrelated existing dashboard resources.
    """
    try:
        lovelace = hass.data.get("lovelace")
        if lovelace is None:
            _LOGGER.warning("Lovelace is not ready; add resource manually: %s", _CARD_RESOURCE)
            return
        if lovelace.resource_mode != "storage":
            _LOGGER.info("Lovelace resources in YAML mode; add manually: %s", _CARD_RESOURCE)
            return
        resources = lovelace.resources
        await resources.async_get_info()  # triggers lazy load before async_items()
        matching = [item for item in resources.async_items()
                    if str(item.get("url", "")).split("?", 1)[0] == _CARD_URL]
        if matching:
            current = matching[0]
            if current.get("url") != _CARD_RESOURCE or current.get("type") != "module":
                await resources.async_update_item(current["id"], {
                    "url": _CARD_RESOURCE, "res_type": "module",
                })
                _LOGGER.info("Updated Ricoh Lovelace resource %s", _CARD_RESOURCE)
        else:
            await resources.async_create_item({"url": _CARD_RESOURCE, "res_type": "module"})
            _LOGGER.info("Registered Ricoh Lovelace resource %s", _CARD_RESOURCE)
    except Exception:
        # Card failures must never prevent SNMP entities from coming online.
        _LOGGER.exception("Could not register Ricoh card resource. Add manually: %s", _CARD_RESOURCE)


async def _async_frontend_setup(hass: HomeAssistant) -> None:
    """Serve the bundled JS once; no CDN or mandatory external card dependency."""
    data = hass.data.setdefault(DOMAIN, {})
    if data.get("_frontend_setup"):
        return
    data["_frontend_setup"] = True
    path = Path(__file__).resolve().parent / "www" / "ricoh-im-c4500-card.js"
    try:
        await hass.http.async_register_static_paths([
            StaticPathConfig(_CARD_URL, str(path), cache_headers=True)
        ])
    except Exception:
        data["_frontend_setup"] = False
        _LOGGER.exception("Failed to serve the Ricoh Lovelace card")
        return

    @callback
    def _schedule_register(event=None) -> None:
        hass.async_create_background_task(
            _async_register_card_resource(hass), "Ricoh register Lovelace card resource"
        )

    if hass.data.get("lovelace") is not None:
        _schedule_register()
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _schedule_register)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register one HA service for all Ricoh entries (no blocking I/O)."""
    service_schema = vol.Schema({
        vol.Required("entry_id"): str,
        vol.Required("bw_counter"): vol.All(vol.Coerce(int), vol.Range(min=0, max=2147483647)),
        vol.Required("color_counter"): vol.All(vol.Coerce(int), vol.Range(min=0, max=2147483647)),
        vol.Required("closing_date"): str,
        vol.Optional("new_period", default=True): bool,
    })

    async def async_set_closing_counters(call):
        entry_id = call.data["entry_id"]
        coordinator = hass.data.get(DOMAIN, {}).get(entry_id)
        if not isinstance(coordinator, RicohCoordinator):
            raise ServiceValidationError("Ricoh config entry was not found or is not loaded")
        quota = coordinator.quota
        try:
            await quota.async_set_baseline(
                bw=call.data["bw_counter"], color=call.data["color_counter"],
                closing_date=call.data["closing_date"],
                current=quota.readings(coordinator.data.metrics if coordinator.data else None),
                new_period=call.data["new_period"],
            )
        except ValueError as exc:
            raise ServiceValidationError(str(exc)) from exc
        if coordinator.data is not None:
            await quota.async_check(coordinator.data.metrics)

    hass.services.async_register(DOMAIN, "set_closing_counters", async_set_closing_counters,
                                 schema=service_schema)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Forward platforms before scheduling a potentially long initial walk."""
    await _async_frontend_setup(hass)
    client = RicohSnmpClient(dict(entry.data))
    coordinator = RicohCoordinator(hass, entry, client)
    coordinator.quota = QuotaManager(
        hass, entry.entry_id, coordinator.async_update_listeners,
    )
    await coordinator.quota.async_load()  # small local JSON, never polls the printer
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        await client.async_close()
        raise
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    # Do not await full 307-row SNMP scan during Home Assistant startup.
    task = hass.async_create_background_task(
        coordinator.async_refresh(), f"Ricoh initial SNMP scan {entry.entry_id}"
    )
    hass.data[DOMAIN].setdefault("_poll_tasks", {})[entry.entry_id] = task
    return True


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Apply poll interval changes by reloading the entry."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    task = hass.data[DOMAIN].get("_poll_tasks", {}).pop(entry.entry_id, None)
    if task and not task.done():
        task.cancel()
    coordinator = hass.data[DOMAIN].pop(entry.entry_id)
    await coordinator.client.async_close()
    return True
