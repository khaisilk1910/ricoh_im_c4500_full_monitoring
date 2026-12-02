"""Live Ricoh printer fault and cover state binary sensors."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import RicohCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator: RicohCoordinator = hass.data[DOMAIN][entry.entry_id]
    added: set[str] = set()

    @callback
    def add_new() -> None:
        keys = [key for key, metric in (coordinator.data.metrics.items() if coordinator.data else [])
                if metric.kind == "binary" and key not in added]
        if not keys:
            return
        added.update(keys)
        async_add_entities([RicohProblemBinarySensor(coordinator, entry, key) for key in keys])

    async_add_entities([RicohQuotaWarning(coordinator, entry, key)
                        for key in ("quota_bw_warning_reached", "quota_color_warning_reached",
                                    "quota_bw_limit_reached", "quota_color_limit_reached")])
    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class RicohProblemBinarySensor(CoordinatorEntity[RicohCoordinator], BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: RicohCoordinator, entry: ConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self.key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = coordinator.data.metrics[key].name
        self._attr_device_class = (
            BinarySensorDeviceClass.OPENING if key.startswith("cover_open_") or key == "any_cover_open"
            else BinarySensorDeviceClass.PROBLEM
        )
        self._attr_icon = (
            "mdi:printer-alert" if key == "printer_problem" else
            "mdi:alert-outline" if key == "printer_warning" else
            "mdi:paperclip" if key == "paper_jam" else
            "mdi:tray-remove" if key == "paper_empty" else
            "mdi:door-open" if "cover" in key else "mdi:printer"
        )
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"Ricoh ({entry.data[CONF_HOST]})",
            manufacturer="Ricoh",
            model=coordinator.data.model[:120] or "Ricoh MFP",
        )

    @property
    def available(self) -> bool:
        metric = self.coordinator.data.metrics.get(self.key)
        return super().available and metric is not None and metric.value is not None

    @property
    def is_on(self) -> bool | None:
        metric = self.coordinator.data.metrics.get(self.key)
        return bool(metric.value) if metric and metric.value is not None else None

    @property
    def extra_state_attributes(self):
        metric = self.coordinator.data.metrics.get(self.key)
        return {**metric.attributes, "ricoh_metric_key": self.key,
                "ricoh_host": self.coordinator.config_entry.data[CONF_HOST],
                "ricoh_entry_id": self.coordinator.config_entry.entry_id} if metric else {}


class RicohQuotaWarning(CoordinatorEntity[RicohCoordinator], BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:alert-circle-outline"

    def __init__(self, coordinator: RicohCoordinator, entry: ConfigEntry, key: str):
        super().__init__(coordinator)
        self.key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = {
            "quota_bw_warning_reached": "Đạt cảnh báo hạn mức đen trắng",
            "quota_color_warning_reached": "Đạt cảnh báo hạn mức màu",
            "quota_bw_limit_reached": "Vượt hạn mức đen trắng",
            "quota_color_limit_reached": "Vượt hạn mức màu",
        }[key]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name=f"Ricoh ({entry.data[CONF_HOST]})",
            manufacturer="Ricoh", model="Ricoh IM C4500",
        )

    @property
    def available(self):
        status = self.coordinator.quota.status(self.coordinator.data.metrics if self.coordinator.data else None)
        return (bool(self.coordinator.last_update_success) and
                status["baseline"] is not None and
                status["bw" if "_bw_" in self.key else "color"] is not None)

    @property
    def is_on(self):
        status = self.coordinator.quota.status(self.coordinator.data.metrics if self.coordinator.data else None)
        key = "bw" if "_bw_" in self.key else "color"
        used = status[key]
        if used is None:
            return None
        threshold = status["limits"][f"{key}_{'warning' if 'warning' in self.key else 'limit'}"]
        return used >= threshold

    @property
    def extra_state_attributes(self):
        return {"ricoh_metric_key": self.key,
                "ricoh_host": self.coordinator.config_entry.data[CONF_HOST],
                "ricoh_entry_id": self.coordinator.config_entry.entry_id}
