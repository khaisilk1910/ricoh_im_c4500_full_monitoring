"""Home Assistant download diagnostics; redact all SNMP credentials."""
from __future__ import annotations
from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from .const import DOMAIN

_SECRET_KEYS = {"community", "username", "auth_key", "priv_key"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    coord = hass.data[DOMAIN].get(entry.entry_id)
    snapshot = coord.data if coord is not None else None
    result = {
        "version": "0.3.0",
        "config": async_redact_data(dict(entry.data), _SECRET_KEYS),
        "options": dict(entry.options),
        "manual_quota": {"configured": bool(coord.quota.baseline) if coord else False,
                         "closing_date": coord.quota.baseline.get("date") if coord and coord.quota.baseline else None,
                         "limits": coord.quota.limits if coord else None,
                         "history_count": len(coord.quota.history) if coord else 0},
        "last_update_success": coord.last_update_success if coord else False,
        "model": snapshot.model if snapshot else None,
        "metrics_count": len(snapshot.metrics) if snapshot else 0,
        "metrics": {
            key: {"value": val.value, "unit": val.unit, "kind": val.kind,
                  "attributes": val.attributes}
            for key, val in (snapshot.metrics if snapshot else {}).items()
        },
    }
    return result
