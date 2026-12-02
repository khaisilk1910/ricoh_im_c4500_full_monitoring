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

# These are the actual report fields exposed by the user's IM C4500.
# The full-color-only row (type 600/403) omits single/two-color pages.
# Total Prints: Color (608) includes those pages and therefore matches the
# counter report; Total Prints: Black & White is type 609.
SOURCE_NAMES = {
    "copy_total": ("counter:copy:total", 200),
    "copy_bw": ("counter:copy:black & white", 201),
    "print_total": ("counter:print:total", 400),
    "print_bw": ("counter:print:black & white", 401),
    "color_total": ("total prints: color", 608),
    "bw_total": ("total prints: black & white", 609),
    "machine_total": ("counter: machine total", 10),
}


def make_dashboard_metrics(metrics: dict[str, Metric]) -> dict[str, Metric]:
    """Map the *same accounting convention* as the Ricoh counter report.

    Prefer printer-reported Total Prints: Color and B&W, never a sum of
    Full Color only. The report's Color includes single/two-color printing.
    When essential rows are missing, omit affected summaries (no guessing).
    """
    lookup: dict[str, Metric] = {}
    for row in metrics.values():
        original = str(row.attributes.get("original_name") or "").strip().casefold()
        if not original or type(row.value) is not int or row.value < 0:
            continue
        lookup.setdefault(original, row)

    selected: dict[str, Metric] = {}
    for key, (name, expected_type) in SOURCE_NAMES.items():
        row = lookup.get(name)
        if row is None:
            continue
        actual_type = row.attributes.get("counter_type")
        if actual_type is not None and actual_type != expected_type:
            continue
        selected[key] = row

    result: dict[str, Metric] = {}

    for key in ("copy_bw", "print_bw", "color_total", "bw_total"):
        source = selected.get(key)
        if source is None:
            continue
        result[f"summary_{key}"] = Metric(
            KEY_LABELS[key], source.value, "tờ", "counter",
            {"source": "Ricoh Private MIB: verified counter-report field",
             "source_name": SOURCE_NAMES[key][0],
             "counter_type": source.attributes.get("counter_type"),
             "oid": source.attributes.get("oid"), "derived": False},
        )

    # The paper report labels Copier:Color and Printer:Color are all color
    # modes, NOT the SNMP 'Full Color' rows. Use each function total minus B&W.
    for key, total_key, bw_key in (
        ("copy_color", "copy_total", "copy_bw"),
        ("print_color", "print_total", "print_bw"),
    ):
        total = selected.get(total_key)
        bw = selected.get(bw_key)
        if total is None or bw is None or total.value < bw.value:
            continue
        result[f"summary_{key}"] = Metric(
            KEY_LABELS[key], int(total.value - bw.value), "tờ", "counter",
            {"source": "Ricoh function total minus B&W",
             "derived": True, "method": f"{total_key} - {bw_key}",
             "source_oids": [total.attributes.get("oid"), bw.attributes.get("oid")]},
        )

    # Diagnostics only: useful for support and avoiding silent source mistakes.
    color = result.get("summary_color_total")
    bw = result.get("summary_bw_total")
    machine = selected.get("machine_total")
    if color is not None and bw is not None and machine is not None:
        difference = int(color.value + bw.value - machine.value)
        result["counter_report_consistency"] = Metric(
            "Đối chiếu tổng counter", "Khớp" if difference == 0 else "Chênh lệch",
            kind="diagnostic",
            attributes={"color_total": color.value, "bw_total": bw.value,
                        "machine_total": machine.value, "difference": difference,
                        "source_oids": [color.attributes.get("oid"), bw.attributes.get("oid"), machine.attributes.get("oid")]},
        )
    return result
