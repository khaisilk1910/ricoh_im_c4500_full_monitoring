"""Pure-Python SNMP parsing, kept independent of Home Assistant for testing."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .const import (
    COUNTER_TABLE, PRINTER_SUPPLIES_ROOT, PRINTER_ALERT_ROOT,
    PRINTER_COVER_ROOT, PRINTER_CONSOLE_TEXT, HR_PRINTER_ROOT,
    PRINTER_ALERT_CRITICAL_EVENTS, PRINTER_ALERT_ALL_EVENTS,
)


@dataclass(frozen=True, slots=True)
class Metric:
    """A Home Assistant sensor metric discovered from SNMP."""

    name: str
    value: str | int | float | None
    unit: str | None = None
    kind: str = "diagnostic"  # counter | measurement | percent | status | diagnostic
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Snapshot:
    metrics: dict[str, Metric]
    model: str


COUNTER_TYPE_NAMES = {
    10: "Tổng máy",
    200: "Copy tổng",
    201: "Copy đen trắng",
    300: "Fax in tổng",
    301: "Fax in đen trắng",
    400: "Printer tổng",
    401: "Printer đen trắng",
    600: "Tổng in màu",
    601: "Tổng in đơn sắc",
    700: "In khổ lớn A3/DLT",
    701: "Số mặt in duplex",
    800: "Tổng theo màn hình máy",
    821: "Printer đen trắng theo màn hình",
    841: "Duplex theo màn hình",
}

# Ricoh model-dependent unit codes.  The live IM C4500 sample contains
# codes 8, 50, 51, 64.  Code 51 (coverage) produces large RAW values
# (e.g. 2,003,803): it is NOT a user-facing percentage.  Code 64
# (time counters) may use device-specific scaling; leave unit unknown.
COUNTER_UNITS = {8: "tờ", 50: "lượt"}


def safe_int(value: Any) -> int | None:
    """Only accept decimal integer SNMP readings."""
    try:
        if value is None or str(value).strip() == "":
            return None
        return int(str(value).strip())
    except (ValueError, TypeError, OverflowError):
        return None


def parse_counters(table: dict[str, str]) -> dict[str, Metric]:
    """Parse EVERY available Ricoh MIB counter row by INDEX, not assumed OIDs.

    The nine columns of ricohEngCounterEntry are:
      2 type, 3 increment, 4 unit, 5 localized name, 6 description,
      7 max, 8 min, 9 current value.
    """
    rows: dict[str, dict[int, str]] = {}
    prefix = COUNTER_TABLE + "."
    for oid, value in table.items():
        if not oid.startswith(prefix):
            continue
        suffix = oid[len(prefix):].split(".")
        if len(suffix) < 2 or not suffix[0].isdigit():
            continue
        col, row_index = int(suffix[0]), ".".join(suffix[1:])
        rows.setdefault(row_index, {})[col] = value

    result: dict[str, Metric] = {}
    for index, fields in rows.items():
        count = safe_int(fields.get(9))
        if count is None:
            continue
        counter_type = safe_int(fields.get(2))
        unit_code = safe_int(fields.get(4))
        native_name = (fields.get(5) or fields.get(6) or "").strip()
        # Prefer the exact text read from the machine.  Some firmware reuses a
        # type code for several distinct counters, and hardcoded labels then
        # hide the true meaning (especially color and paper-size counters).
        friendly = native_name or COUNTER_TYPE_NAMES.get(counter_type) or f"Loại {counter_type or 'không rõ'}"
        if friendly.lower().startswith("counter:"):
            friendly = friendly[8:].strip()
        unit = COUNTER_UNITS.get(unit_code)
        # Unit 51 = raw coverage metric in this capture, not a percent.
        # Unit 64 = device-specific time reading; neither is safe to mark
        # as a total_increasing value without confirming the unit semantics.
        kind = "measurement" if unit_code in (51, 64) else "counter"
        result[f"ricoh_counter_{index.replace('.', '_')}"] = Metric(
            name=f"Counter {friendly} [#{index}]",
            value=count,
            unit=unit,
            kind=kind,
            attributes={
                "source": "Ricoh Private MIB ricohEngCounterTable",
                "index": index,
                "counter_type": counter_type,
                "counter_unit_code": unit_code,
                "original_name": fields.get(5),
                "description": fields.get(6),
                "increment_code": safe_int(fields.get(3)),
                "minimum": safe_int(fields.get(8)),
                "maximum": safe_int(fields.get(7)),
                "oid": f"{COUNTER_TABLE}.9.{index}",
            },
        )
    return result


def parse_table_rows(raw: dict[str, str], root: str) -> dict[str, dict[int, str]]:
    """Return SNMP table indexed by all remaining OID components."""
    prefix = root + "."
    rows: dict[str, dict[int, str]] = {}
    for oid, value in raw.items():
        if not oid.startswith(prefix):
            continue
        suffix = oid[len(prefix):].split(".")
        if len(suffix) < 2 or not suffix[0].isdigit():
            continue
        col, index = int(suffix[0]), ".".join(suffix[1:])
        rows.setdefault(index, {})[col] = value
    return rows


TONER_NAMES = {
    "black": "Mực đen (K)",
    "cyan": "Mực xanh Cyan (C)",
    "magenta": "Mực đỏ Magenta (M)",
    "yellow": "Mực vàng Yellow (Y)",
}


def parse_toner_supplies(raw: dict[str, str]) -> dict[str, Metric]:
    """Build named toner sensors from the RFC 3805 Printer-MIB supply table.

    Recognizes supplies by their description and supply type rather than
    assuming stable row numbers.  Unlike consumed toner, a waste receptacle's
    reported level means FREE SPACE, not the amount of waste already inside.
    """
    rows = parse_table_rows(raw, PRINTER_SUPPLIES_ROOT)
    metrics: dict[str, Metric] = {}
    for index, row in sorted(rows.items()):
        label = (row.get(6) or "").strip()
        normalized = " ".join(label.casefold().replace("-", " ").split())
        supply_class = safe_int(row.get(4))
        supply_type = safe_int(row.get(5))
        maximum = safe_int(row.get(8))
        current = safe_int(row.get(9))

        # -1/-2/-3 in RFC 3805 are sentinel values, NOT percentages.
        if maximum is None or maximum <= 0 or current is None or not 0 <= current <= maximum:
            continue
        percentage = round(100 * current / maximum, 1)
        if percentage.is_integer():
            percentage = int(percentage)
        attrs = {
            "source": "Printer-MIB RFC 3805 prtMarkerSuppliesTable",
            "supply_description": label,
            "index": index,
            "raw_level": current,
            "max_capacity": maximum,
            "supply_unit_code": safe_int(row.get(7)),
            "supply_class_code": supply_class,
            "supply_type_code": supply_type,
            "oid": f"{PRINTER_SUPPLIES_ROOT}.9.{index}",
        }

        if "waste" in normalized and "toner" in normalized:
            # receptacleThatIsFilled(4): level = remaining capacity per RFC3805
            if supply_class != 4 or supply_type != 4:
                continue
            metrics.setdefault("waste_toner_free", Metric(
                "Chỗ trống hộp mực thải", percentage, "%", "percent",
                {**attrs, "meaning": "Remaining free capacity (not waste fill level)",
                 "nearly_full": percentage <= 10},
            ))
            continue

        if supply_type != 3 or supply_class != 3:  # consumable toner
            continue
        # Descriptions from user's IM C4500: Black/Cyan/Magenta/Yellow Toner.
        # No assumption that index order matches the colors.
        color = next((c for c in TONER_NAMES if c in normalized), None)
        if color is None:
            continue
        metrics.setdefault(f"toner_{color}", Metric(
            TONER_NAMES[color], percentage, "%", "percent",
            {**attrs, "low": percentage <= 20},
        ))

    if any(key.startswith("toner_") for key in metrics):
        low_colors = [key.removeprefix("toner_") for key, metric in metrics.items()
                      if key.startswith("toner_") and metric.value is not None and metric.value <= 20]
        metrics["toner_low_count"] = Metric(
            "Số màu mực sắp hết (≤20%)", len(low_colors), "màu", "measurement",
            {"low_colors": low_colors, "threshold_percent": 20,
             "toner_colors_detected": sum(key.startswith("toner_") for key in metrics)},
        )
    return metrics


# Printer-MIB alert codes (RFC 3805 / IANA-PRINTER-MIB). Any unlisted code
# retains its numeric value rather than being mislabeled.
ALERT_CODE_NAMES = {
    3: "Nắp mở", 5: "Khóa an toàn mở", 8: "Kẹt giấy",
    9: "Thiếu bộ phận", 10: "Bộ phận gần hết tuổi thọ",
    11: "Bộ phận hết tuổi thọ", 12: "Vật tư sắp hết",
    13: "Hết vật tư", 14: "Bộ phận gần đầy",
    15: "Bộ phận đầy", 22: "Bộ phận ngoại tuyến",
    29: "Lỗi có thể phục hồi", 30: "Lỗi không thể tự phục hồi",
    33: "Lỗi động cơ", 34: "Hết bộ nhớ",
    35: "Nhiệt độ quá thấp", 36: "Nhiệt độ quá cao",
    38: "Lỗi cảm biến nhiệt", 501: "Cửa mở",
    801: "Thiếu khay giấy", 807: "Giấy sắp hết", 808: "Hết giấy",
}

HR_ERROR_BITS = {
    0: "Giấy sắp hết", 1: "Hết giấy", 2: "Mực sắp hết",
    3: "Hết mực", 4: "Nắp mở", 5: "Kẹt giấy",
    6: "Máy offline", 7: "Cần bảo trì/sửa chữa",
    8: "Thiếu khay giấy", 9: "Thiếu khay đầu ra",
    10: "Thiếu vật tư", 11: "Khay ra gần đầy",
    12: "Khay ra đầy", 13: "Khay giấy trống",
    14: "Quá hạn bảo trì phòng ngừa",
}
# Some conditions are warnings; noPaper, jammed, doorOpen, etc. are faults.
HR_CRITICAL_BITS = {1, 3, 4, 5, 6, 8, 9, 10, 12, 13}
HR_WARNING_BITS = {0, 2, 7, 11, 14}


def decode_hr_printer_error_bits(value: str | None) -> set[int] | None:
    """Decode RFC 2790 hrPrinterDetectedErrorState (MSB-first bytes).

    PySNMP prettyPrint renders binary OCTET STRING values typically as 0xHEX.
    When rendering is ambiguous, return None rather than claiming no faults.
    """
    if value is None:
        return None
    txt = value.strip()
    try:
        if txt.lower().startswith("0x"):
            hexstr = txt[2:]
            if len(hexstr) % 2:
                return None
            data = bytes.fromhex(hexstr)
        elif txt.startswith("Hex-STRING:"):
            data = bytes.fromhex(txt.split(":", 1)[1].strip())
        elif txt == "":
            data = b""
        else:
            # A printable string of zeroes would be ambiguous; don't guess.
            if all(32 <= ord(c) < 127 for c in txt):
                return None
            data = txt.encode("latin-1")
    except (ValueError, UnicodeError):
        return None
    return {byte_index * 8 + bit for byte_index, byte in enumerate(data)
            for bit in range(8) if byte & (1 << (7 - bit))}


def parse_printer_faults(
    alert_raw: dict[str, str],
    cover_raw: dict[str, str],
    console_raw: dict[str, str],
    hr_raw: dict[str, str],
    general: dict[str, str],
) -> dict[str, Metric]:
    """Return active alerts, error flags, cover statuses and the panel text.

    Do not manufacture an OK state when the agent has no readable fault
    signals. Alert event totals are historical since boot, not active alarms.
    """
    metrics: dict[str, Metric] = {}
    alert_rows = parse_table_rows(alert_raw, PRINTER_ALERT_ROOT)
    alerts: list[dict[str, Any]] = []
    for idx, row in sorted(alert_rows.items()):
        severity = safe_int(row.get(2))
        code = safe_int(row.get(7))
        description = (row.get(8) or "").strip()
        message = description or ALERT_CODE_NAMES.get(code, f"Cảnh báo SNMP {code if code is not None else idx}")
        alerts.append({
            "index": idx, "severity": severity,
            "severity_name": {3: "critical", 4: "warning", 5: "warning"}.get(severity, "other"),
            "code": code, "message": message, "group": safe_int(row.get(4)),
            "group_index": safe_int(row.get(5)), "location": safe_int(row.get(6)),
            "oid": f"{PRINTER_ALERT_ROOT}.7.{idx}",
        })

    critical = [a for a in alerts if a["severity"] == 3]
    warnings = [a for a in alerts if a["severity"] in (4, 5)]
    history_available = any(key in general for key in (PRINTER_ALERT_CRITICAL_EVENTS, PRINTER_ALERT_ALL_EVENTS))
    alert_supported = history_available or bool(alert_raw)
    if alert_supported:
        metrics["active_alerts"] = Metric(
            "Cảnh báo đang hoạt động", len(alerts), "cảnh báo", "measurement",
            {"alerts": alerts[:40], "source": "Printer-MIB prtAlertTable"},
        )
        metrics["critical_alerts"] = Metric(
            "Lỗi nghiêm trọng đang hoạt động", len(critical), "lỗi", "measurement",
            {"alerts": critical[:30]},
        )
        metrics["warning_alerts"] = Metric(
            "Cảnh báo không nghiêm trọng", len(warnings), "cảnh báo", "measurement",
            {"alerts": warnings[:30]},
        )
        metrics["current_error_message"] = Metric(
            "Nội dung lỗi máy in", "; ".join(a["message"] for a in alerts)[:255] if alerts else "Không có cảnh báo",
            kind="status", attributes={"alerts": alerts[:40], "source": "prtAlertTable"},
        )
    for key, label, oid in (
        ("historical_critical_events", "Tổng sự kiện lỗi nghiêm trọng từ khi khởi động", PRINTER_ALERT_CRITICAL_EVENTS),
        ("historical_all_events", "Tổng sự kiện cảnh báo từ khi khởi động", PRINTER_ALERT_ALL_EVENTS),
    ):
        n = safe_int(general.get(oid))
        if n is not None:
            metrics[key] = Metric(label, n, "sự kiện", "counter", {"oid": oid, "note": "Đếm sự kiện từ lúc khởi động; không phải số lỗi hiện hành"})

    cover_rows = parse_table_rows(cover_raw, PRINTER_COVER_ROOT)
    readable_covers: list[tuple[str, str, bool]] = []
    for idx, row in sorted(cover_rows.items()):
        code = safe_int(row.get(3))
        if code not in (3, 4, 5, 6):
            continue
        is_open = code in (3, 5)
        name = (row.get(2) or f"Nắp #{idx}").strip()
        readable_covers.append((idx, name, is_open))
        metrics[f"cover_open_{idx.replace('.', '_')}"] = Metric(
            f"{name} đang mở", is_open, kind="binary",
            attributes={"oid": f"{PRINTER_COVER_ROOT}.3.{idx}", "code": code, "cover": name},
        )

    console_lines = [text.strip() for oid, text in sorted(console_raw.items())
                     if oid.startswith(PRINTER_CONSOLE_TEXT + ".") and text.strip()]
    if console_lines:
        metrics["console_message"] = Metric(
            "Thông báo màn hình máy in", " | ".join(console_lines)[:255],
            kind="status", attributes={"lines": console_lines[:20], "source": "prtConsoleDisplayBufferText"},
        )
        metrics["printer_status"] = Metric(
            "Trạng thái máy in", " | ".join(console_lines)[:255],
            kind="status", attributes={"source": "Printer-MIB console"},
        )

    hr_rows = parse_table_rows(hr_raw, HR_PRINTER_ROOT)
    detected_bits: set[int] = set()
    hr_known = False
    for idx, row in sorted(hr_rows.items()):
        status = safe_int(row.get(1))
        if status is not None and "printer_status" not in metrics:
            metrics["printer_status"] = Metric(
                "Trạng thái máy in", {1:"Khác", 2:"Không xác định", 3:"Sẵn sàng", 4:"Đang in", 5:"Khởi động"}.get(status, str(status)),
                kind="status", attributes={"oid": f"{HR_PRINTER_ROOT}.1.{idx}", "code": status},
            )
        bits = decode_hr_printer_error_bits(row.get(2))
        if bits is not None:
            detected_bits.update(bits)
            hr_known = True
    if hr_known:
        metrics["hr_printer_error_bits"] = Metric(
            "Mã lỗi Host Resources", ", ".join(HR_ERROR_BITS.get(i, f"bit {i}") for i in sorted(detected_bits)) or "Không có lỗi",
            kind="diagnostic", attributes={"bits": sorted(detected_bits), "source": "hrPrinterDetectedErrorState"},
        )

    # A fault is an active critical SNMP alert, a host resources critical
    # error, or an explicitly open cover. Low-toner warnings remain warnings.
    cover_open = any(open_ for _, _, open_ in readable_covers)
    alert_jam = any(a["code"] == 8 or "jam" in a["message"].lower() or "kẹt giấy" in a["message"].lower() for a in alerts)
    alert_paper_empty = any(a["code"] in (13, 808) and (a["group"] in (8, None) or a["code"] == 808)
                            for a in alerts)
    warning_hr = detected_bits.intersection(HR_WARNING_BITS)
    critical_hr = detected_bits.intersection(HR_CRITICAL_BITS)
    known = alert_supported or hr_known
    metrics["printer_problem"] = Metric(
        "Máy in đang lỗi", bool(critical or critical_hr or cover_open or alert_jam or alert_paper_empty) if (known or cover_open) else None,
        kind="binary", attributes={
            "critical_alerts": critical[:20], "host_resource_error_bits": sorted(critical_hr),
            "cover_open_names": [name for _, name, opened in readable_covers if opened],
            "detection_sources": [x for x, yes in (("Printer-MIB alerts", alert_supported), ("Host Resources", hr_known), ("Cover table", bool(readable_covers))) if yes],
        },
    )
    metrics["printer_warning"] = Metric(
        "Máy in có cảnh báo", bool(warnings or warning_hr) if known else None, kind="binary",
        attributes={"warning_alerts": warnings[:20], "host_resource_warning_bits": sorted(warning_hr)},
    )
    metrics["paper_jam"] = Metric(
        "Máy bị kẹt giấy", bool(alert_jam or 5 in detected_bits) if known else None, kind="binary",
        attributes={"source": "prtAlertTable/hrPrinterDetectedErrorState"},
    )
    metrics["paper_empty"] = Metric(
        "Máy báo hết giấy", bool(alert_paper_empty or 1 in detected_bits or 13 in detected_bits) if known else None,
        kind="binary", attributes={"note": "Chỉ báo lỗi hết giấy do máy thông báo, không kiểm tra khay bypass không dùng"},
    )
    metrics["any_cover_open"] = Metric(
        "Có nắp máy đang mở", cover_open if readable_covers else (any(a["code"] in (3, 5, 501) for a in alerts) if alert_supported else None),
        kind="binary", attributes={"open_covers": [name for _, name, opened in readable_covers if opened]},
    )
    metrics["fault_monitoring"] = Metric(
        "Giám sát lỗi SNMP", "Đã nhận dữ liệu" if known else "Chưa xác nhận khả năng đọc lỗi",
        kind="diagnostic", attributes={"alert_table_rows": len(alert_rows),
            "alert_event_counters_available": history_available, "host_resources_error_bits_available": hr_known,
            "readable_covers": len(readable_covers), "console_lines": len(console_lines)},
    )
    return metrics
