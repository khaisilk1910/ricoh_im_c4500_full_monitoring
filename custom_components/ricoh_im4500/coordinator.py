"""Asynchronous polling coordinator with transition logging, never secrets."""
from __future__ import annotations

import logging
from datetime import timedelta
from time import monotonic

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
            hass, _LOGGER, config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=int(
                entry.options.get(CONF_POLL_INTERVAL, entry.data.get(CONF_POLL_INTERVAL, DEFAULT_INTERVAL))
            )),
        )
        self.client = client
        self._entry_id = entry.entry_id

    async def _async_update_data(self) -> Snapshot:
        start = monotonic()
        try:
            result = await self.client.async_poll()
        except Exception as exc:
            _LOGGER.warning("Ricoh SNMP poll failed entry=%s type=%s details=%s",
                            self._entry_id, type(exc).__name__, exc)
            raise UpdateFailed(f"Ricoh SNMP poll failed ({type(exc).__name__}): {exc}") from exc
        report_check = result.metrics.get("counter_report_consistency")
        if report_check and report_check.value != "Kh\u1edbp":
            old_check = self.data.metrics.get("counter_report_consistency") if self.data else None
            old_diff = old_check.attributes.get("difference") if old_check else None
            diff = report_check.attributes.get("difference")
            if diff != old_diff:
                _LOGGER.warning("Ricoh report counters do not match machine total "
                                "entry=%s difference=%s report_color=%s report_bw=%s machine=%s",
                                self._entry_id, diff,
                                report_check.attributes.get("color_total"),
                                report_check.attributes.get("bw_total"),
                                report_check.attributes.get("machine_total"))
        if hasattr(self, "quota"):
            await self.quota.async_check(result.metrics)
        elapsed = monotonic() - start
        old = self.data.metrics.get("printer_problem") if self.data else None
        new = result.metrics.get("printer_problem")
        if new and (old is None or old.value != new.value):
            if new.value is True:
                detail = result.metrics.get("current_error_message")
                _LOGGER.warning("Ricoh reported an active printer fault entry=%s: %s",
                                self._entry_id, detail.value if detail else "no alert detail")
            elif new.value is False:
                _LOGGER.info("Ricoh printer fault cleared entry=%s", self._entry_id)
        _LOGGER.debug("Ricoh polled entry=%s in %.2fs; counter_rows=%s; metrics=%s; alerts=%s",
                      self._entry_id, elapsed,
                      result.metrics.get("counters_discovered").value if result.metrics.get("counters_discovered") else "n/a",
                      len(result.metrics),
                      result.metrics.get("active_alerts").value if result.metrics.get("active_alerts") else "n/a")
        return result
