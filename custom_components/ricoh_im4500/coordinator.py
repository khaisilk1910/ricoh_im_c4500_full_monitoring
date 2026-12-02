"""Update coordinator that detects all counters and other SNMP metrics."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_POLL_INTERVAL, DEFAULT_INTERVAL, DOMAIN
from .model import Snapshot
from .snmp_client import RicohSnmpClient

_LOGGER = logging.getLogger(__name__)


class RicohCoordinator(DataUpdateCoordinator[Snapshot]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: RicohSnmpClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=int(entry.data.get(CONF_POLL_INTERVAL, DEFAULT_INTERVAL))),
        )
        self.client = client

    async def _async_update_data(self) -> Snapshot:
        try:
            return await self.client.async_poll()
        except Exception as exc:
            raise UpdateFailed(f"Lỗi đọc SNMP từ máy in: {exc}") from exc
