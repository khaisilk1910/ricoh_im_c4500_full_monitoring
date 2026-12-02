"""Manual Ricoh meter readings and irregular billing periods.

All arithmetic is pure and deterministic; the controller persists per config entry.
No meter reset is assumed on the first of the calendar month.
"""
from __future__ import annotations

import asyncio
from datetime import date
import logging

from homeassistant.components import persistent_notification
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

_LOGGER = logging.getLogger(__name__)
DEFAULT_LIMITS = {"bw_limit": 2500, "color_limit": 500, "bw_warning": 2000, "color_warning": 450}
MAX_HISTORY = 36


def validate_readings(bw: int, color: int, closing_date: str, current: tuple[int | None, int | None] | None = None) -> dict:
    """Reject unsupported dates, negative readings and impossible negative consumption."""
    if type(bw) is not int or type(color) is not int or not 0 <= bw <= 2_147_483_647 or not 0 <= color <= 2_147_483_647:
        raise ValueError("Counter phải là số nguyên không âm, không lớn hơn 2147483647")
    try:
        parsed = date.fromisoformat(closing_date)
    except (TypeError, ValueError) as exc:
        raise ValueError("Ngày chốt phải theo YYYY-MM-DD") from exc
    if parsed > dt_util.now().date():
        raise ValueError("Ngày chốt không được nằm trong tương lai")
    if current:
        curr_bw, curr_color = current
        if curr_bw is not None and bw > curr_bw:
            raise ValueError(f"Mốc B&W ({bw}) lớn hơn counter hiện tại ({curr_bw})")
        if curr_color is not None and color > curr_color:
            raise ValueError(f"Mốc Color ({color}) lớn hơn counter hiện tại ({curr_color})")
    return {"bw": bw, "color": color, "date": closing_date}


def compute_usage(baseline: dict | None, current: tuple[int | None, int | None]) -> dict:
    """Never return a negative usage; a printer counter reset is an error."""
    bw, color = current
    if baseline is None:
        return {"bw": None, "color": None, "counter_reset": False}
    out = {"bw": None, "color": None, "counter_reset": False}
    for key, reading in (("bw", bw), ("color", color)):
        if reading is None:
            continue
        diff = reading - baseline[key]
        if diff < 0:
            out["counter_reset"] = True
        else:
            out[key] = diff
    return out


class QuotaManager:
    """One Store per HA device. Only writes at closing and alert transitions."""
    def __init__(self, hass, entry_id: str, on_change):
        self.hass = hass
        self.entry_id = entry_id
        self.store = Store(hass, 1, f"ricoh_im4500_quota_{entry_id}")
        self._data = {"baseline": None, "limits": DEFAULT_LIMITS.copy(), "notified": [], "history": []}
        self._lock = asyncio.Lock()
        self._on_change = on_change

    async def async_load(self):
        saved = await self.store.async_load()
        if isinstance(saved, dict):
            self._data = {"baseline": saved.get("baseline"),
                          "limits": {**DEFAULT_LIMITS, **(saved.get("limits") or {})},
                          "notified": list(saved.get("notified") or []),
                          "history": list(saved.get("history") or [])[-MAX_HISTORY:]}

    @property
    def baseline(self):
        return self._data["baseline"]

    @property
    def limits(self):
        return self._data["limits"]

    @property
    def history(self):
        return self._data["history"]

    def readings(self, metrics: dict | None) -> tuple[int | None, int | None]:
        def get(key):
            metric = (metrics or {}).get(key)
            value = getattr(metric, "value", None)
            return value if type(value) is int and value >= 0 else None
        return get("summary_bw_total"), get("summary_color_total")

    def status(self, metrics: dict | None) -> dict:
        used = compute_usage(self.baseline, self.readings(metrics))
        limits = self.limits
        return {**used, "baseline": self.baseline, "limits": limits,
                "history": self.history, "notified": self._data["notified"]}

    async def async_set_baseline(self, *, bw: int, color: int, closing_date: str,
                                 current: tuple[int | None, int | None] | None,
                                 new_period: bool = True, limits: dict | None = None):
        reading = validate_readings(bw, color, closing_date, current)
        async with self._lock:
            previous = self.baseline
            if previous and closing_date < previous["date"] and new_period:
                raise ValueError("Ngày chốt kỳ mới không thể trước ngày chốt đang lưu")
            updated = self.limits.copy()
            if limits:
                updated.update(limits)
            if (updated["bw_warning"] > updated["bw_limit"] or updated["color_warning"] > updated["color_limit"]):
                raise ValueError("Ngưỡng cảnh báo phải nhỏ hơn hoặc bằng hạn mức")
            if previous and new_period:
                record = {"from": previous["date"], "to": closing_date,
                          "bw_start": previous["bw"], "bw_end": bw,
                          "color_start": previous["color"], "color_end": color,
                          "bw_used": bw - previous["bw"], "color_used": color - previous["color"]}
                if record["bw_used"] < 0 or record["color_used"] < 0:
                    raise ValueError("Số chốt kỳ mới không thể thấp hơn số chốt kỳ trước")
                self._data["history"] = [*self.history, record][-MAX_HISTORY:]
            self._data["baseline"] = reading
            self._data["limits"] = updated
            if new_period or previous is None:
                self._data["notified"] = []
            await self.store.async_save(self._data)
        _LOGGER.info("Ricoh quota %s saved entry=%s date=%s (no credentials)",
                     "new period" if new_period else "corrected baseline", self.entry_id, closing_date)
        self._on_change()

    async def async_check(self, metrics: dict | None):
        """Notify at threshold transitions, once per period, independently of polls."""
        if not self.baseline:
            return
        changed = False
        async with self._lock:
            status = self.status(metrics)
            if status["counter_reset"]:
                _LOGGER.error("Ricoh meter lower than closing counter; entry=%s. "
                              "No quota alert will be sent until readings are corrected.", self.entry_id)
                return
            for key, title in (("bw", "đen trắng"), ("color", "màu")):
                used = status[key]
                if used is None:
                    continue
                for kind, threshold in (("warning", self.limits[f"{key}_warning"]),
                                        ("limit", self.limits[f"{key}_limit"])):
                    marker = f"{key}_{kind}"
                    if used < threshold or marker in self._data["notified"]:
                        continue
                    limit = self.limits[f"{key}_limit"]
                    message = (f"Ricoh IM C4500: kỳ chốt từ {self.baseline['date']}, "
                               f"đã sử dụng **{used:,}/{limit:,} trang {title}**. "
                               f"{'Đã đạt/vượt hạn mức!' if kind == 'limit' else 'Đã đến ngưỡng cảnh báo.'}")
                    try:
                        persistent_notification.async_create(
                            self.hass, message,
                            title=f"Ricoh: {'Vượt hạn mức' if kind=='limit' else 'Cảnh báo'} in {title}",
                            notification_id=f"ricoh_quota_{self.entry_id}_{self.baseline['date']}_{marker}",
                        )
                    except Exception:
                        _LOGGER.exception("Failed to create Ricoh quota notification entry=%s key=%s", self.entry_id, marker)
                        continue
                    self._data["notified"].append(marker)
                    changed = True
                    _LOGGER.warning("Ricoh quota threshold entry=%s metric=%s used=%s limit=%s",
                                    self.entry_id, marker, used, limit)
            if changed:
                try:
                    await self.store.async_save(self._data)
                except Exception:
                    _LOGGER.exception("Unable to persist Ricoh quota notification flags entry=%s", self.entry_id)
        if changed:
            self._on_change()
