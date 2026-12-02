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
                "ricoh_host": self.coordinator.config_entry.data[CONF_HOST]} if metric else {}
