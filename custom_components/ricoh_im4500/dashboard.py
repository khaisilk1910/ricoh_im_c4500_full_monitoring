"""Small, testable dashboard summary composed from real Ricoh table rows.

Never use an arbitrary 'Total Prints' counter for the six fields on the
user's printed counter report. Its two totals are sums of copy + printer.
"""
from __future__ import annotations
from .model import Metric

KEY_LABELS = {
    "copy_color": "Copy màu",
    "copy_bw": "Copy đen trắng",
    "print_color": "Printer màu",
    "print_bw": "Printer đen trắng",
    "color_total": "Tổng màu",
    "bw_total": "Tổng đen trắng",
}

SOURCE_NAMES = {
    "copy_color": "counter:copy:full color",
    "copy_bw": "counter:copy:black & white",
    "print_color": "counter:print:full color",
    "print_bw": "counter:print:black & white",
}


def make_dashboard_metrics(metrics: dict[str, Metric]) -> dict[str, Metric]:
    """Generate stable IDs for the six counter fields, only when supported.

    Source rows are identified by their *original* printer-reported names,
    not by guessed table order. If any source row is missing, omit that field.
    """
    lookup = {}
    for metric in metrics.values():
        original = str(metric.attributes.get("original_name") or "").strip().casefold()
        if original and isinstance(metric.value, int) and metric.value >= 0:
            lookup.setdefault(original, metric)
    result: dict[str, Metric] = {}
    for key, original in SOURCE_NAMES.items():
        row = lookup.get(original)
        if row is None:
            continue
        result[f"summary_{key}"] = Metric(
            KEY_LABELS[key], row.value, "tờ", "counter",
            {"source": "Ricoh Private MIB", "original_name": original,
             "oid": row.attributes.get("oid"), "derived": False},
        )
    for key, parts in (("color_total", ("copy_color", "print_color")),
                       ("bw_total", ("copy_bw", "print_bw"))):
        values = [result.get(f"summary_{part}") for part in parts]
        if any(item is None for item in values):
            continue
        result[f"summary_{key}"] = Metric(
            KEY_LABELS[key], sum(int(item.value) for item in values), "tờ", "counter",
            {"source": "Computed from copy and printer counter values in the same SNMP poll",
             "derived": True, "members": list(parts),
             "source_oids": [item.attributes.get("oid") for item in values]},
        )
    return result
