"""Dynamic HA sensors: every exposed Ricoh counter gets an entity."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import RicohCoordinator
from .model import Metric


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator: RicohCoordinator = hass.data[DOMAIN][entry.entry_id]
    added: set[str] = set()

    @callback
    def add_new_sensors() -> None:
        new = [key for key, metric in (coordinator.data.metrics.items() if coordinator.data else []) if key not in added and metric.kind != "binary"]
        if not new:
            return
        added.update(new)
        async_add_entities([RicohSensor(coordinator, entry, key) for key in new])

    async_add_entities([RicohQuotaSensor(coordinator, entry, key) for key in QUOTA_KEYS])
    add_new_sensors()
    entry.async_on_unload(coordinator.async_add_listener(add_new_sensors))


class RicohSensor(CoordinatorEntity[RicohCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: RicohCoordinator, entry: ConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self.key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        initial = coordinator.data.metrics[key]
        self.entity_description = SensorEntityDescription(key=key, name=initial.name)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"Ricoh ({entry.data[CONF_HOST]})",
            manufacturer="Ricoh",
            model=coordinator.data.model[:120] or "Ricoh MFP",
        )
        self._attr_icon = self._icon_for_key(key)
        if initial.kind == "diagnostic":
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif initial.kind == "counter":
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        elif initial.kind in ("measurement", "percent"):
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @staticmethod
    def _icon_for_key(key: str) -> str:
        if key.startswith("summary_"): return "mdi:chart-bar"
        if key.startswith("toner_"): return "mdi:water-percent"
        if key == "waste_toner_free": return "mdi:delete-empty"
        if key in ("current_error_message", "critical_alerts", "active_alerts", "warning_alerts"): return "mdi:alert-circle-outline"
        if key.startswith("paper_"): return "mdi:tray-full"
        if key.startswith("ricoh_counter_"): return "mdi:counter"
        if key in ("printer_status", "console_message"): return "mdi:printer-check"
        return "mdi:printer"

    @property
    def available(self) -> bool:
        return super().available and self.key in self.coordinator.data.metrics

    @property
    def _metric(self) -> Metric | None:
        return self.coordinator.data.metrics.get(self.key)

    @property
    def native_value(self):
        metric = self._metric
        return metric.value if metric else None

    @property
    def native_unit_of_measurement(self) -> str | None:
        metric = self._metric
        return metric.unit if metric else None

    @property
    def extra_state_attributes(self):
        metric = self._metric
        return {**metric.attributes, "ricoh_metric_key": self.key,
                "ricoh_host": self.coordinator.config_entry.data[CONF_HOST],
                "ricoh_entry_id": self.coordinator.config_entry.entry_id} if metric else {}


QUOTA_KEYS = (
    "quota_bw_used", "quota_color_used", "quota_bw_remaining", "quota_color_remaining",
    "quota_bw_baseline", "quota_color_baseline", "quota_period_date", "quota_history_count",
)
QUOTA_NAMES = {
    "quota_bw_used": "Kỳ này in đen trắng", "quota_color_used": "Kỳ này in màu",
    "quota_bw_remaining": "Còn lại hạn mức đen trắng", "quota_color_remaining": "Còn lại hạn mức màu",
    "quota_bw_baseline": "Số chốt kỳ trước đen trắng", "quota_color_baseline": "Số chốt kỳ trước màu",
    "quota_period_date": "Ngày chốt gần nhất", "quota_history_count": "Số kỳ đã chốt",
}


class RicohQuotaSensor(CoordinatorEntity[RicohCoordinator], SensorEntity):
    """Counter-difference sensors, from persisted manual closing readings."""
    _attr_has_entity_name = True

    def __init__(self, coordinator: RicohCoordinator, entry: ConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self.key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = QUOTA_NAMES[key]
        self._attr_icon = "mdi:calendar-check" if key == "quota_period_date" else "mdi:chart-bar"
        if key in ("quota_bw_used", "quota_color_used", "quota_bw_remaining", "quota_color_remaining"):
            self._attr_native_unit_of_measurement = "trang"
            self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name=f"Ricoh ({entry.data[CONF_HOST]})",
            manufacturer="Ricoh", model="Ricoh IM C4500",
        )

    @property
    def available(self) -> bool:
        # Closing metadata remains available when SNMP is offline, but
        # *current-period usage* must not masquerade as a fresh reading.
        if self.key in ("quota_period_date", "quota_bw_baseline", "quota_color_baseline", "quota_history_count"):
            return True
        return bool(self.coordinator.last_update_success and self.coordinator.data is not None)

    @property
    def native_value(self):
        quota = self.coordinator.quota
        status = quota.status(self.coordinator.data.metrics if self.coordinator.data else None)
        baseline = status["baseline"]
        if self.key == "quota_period_date":
            return baseline["date"] if baseline else None
        if self.key == "quota_history_count":
            return len(status["history"])
        if self.key.endswith("_baseline"):
            return baseline[self.key.split("_")[1]] if baseline else None
        color = "bw" if "_bw_" in self.key else "color"
        value = status[color]
        if value is None:
            return None
        if self.key.endswith("_used"):
            return value
        return status["limits"][f"{color}_limit"] - value

    @property
    def extra_state_attributes(self):
        quota = self.coordinator.quota
        status = quota.status(self.coordinator.data.metrics if self.coordinator.data else None)
        attrs = {"ricoh_metric_key": self.key,
                 "ricoh_host": self.coordinator.config_entry.data[CONF_HOST],
                 "ricoh_entry_id": self.coordinator.config_entry.entry_id,
                 "quota_limits": status["limits"],
                 "counter_reset_detected": status["counter_reset"]}
        if self.key == "quota_period_date":
            attrs["history"] = status["history"]
            attrs["baseline"] = status["baseline"]
            attrs["notifications_sent"] = status["notified"]
        return attrs
