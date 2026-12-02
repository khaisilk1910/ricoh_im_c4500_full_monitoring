"""Async, read-only SNMP collection for Ricoh devices; no SET operations."""

from __future__ import annotations

import logging
from typing import Any

from pysnmp.hlapi.v3arch.asyncio import (
    CommunityData,
    ContextData,
    ObjectIdentity,
    ObjectType,
    SnmpEngine,
    UdpTransportTarget,
    USM_AUTH_HMAC96_SHA,
    USM_AUTH_HMAC192_SHA256,
    USM_PRIV_CFB128_AES,
    UsmUserData,
    bulk_walk_cmd,
    get_cmd,
    next_cmd,
    walk_cmd,
)
from pysnmp.proto.rfc1905 import EndOfMibView, NoSuchInstance, NoSuchObject

from .const import (
    CONF_AUTH_KEY, CONF_AUTH_PROTOCOL, CONF_COMMUNITY, CONF_CONTEXT_NAME, CONF_PRIV_KEY,
    CONF_SNMP_VERSION, CONF_USERNAME, COUNTER_TABLE, DEFAULT_PORT,
    PRINTER_ALERT_ROOT, PRINTER_INPUT_ROOT, PRINTER_MARKER_LIFE,
    PRINTER_COVER_ROOT, PRINTER_CONSOLE_TEXT, HR_PRINTER_ROOT,
    PRINTER_ALERT_CRITICAL_EVENTS, PRINTER_ALERT_ALL_EVENTS,
    PRINTER_SUPPLIES_ROOT, RICOH_COPY, RICOH_FAX,
    RICOH_PRINT, RICOH_TONER, RICOH_TOTAL, SNMP_V3,
    SYS_DESCR, SYS_NAME, SYS_UPTIME, DEFAULT_CONTEXT_NAME,
)
from .model import Metric, Snapshot, parse_counters, parse_table_rows, parse_toner_supplies, parse_printer_faults, safe_int
from .dashboard import make_dashboard_metrics

_LOGGER = logging.getLogger(__name__)

SCALARS = {
    "total": (RICOH_TOTAL, "Tổng bản in Ricoh"),
    "printer": (RICOH_PRINT, "Tổng in máy tính Ricoh"),
    "copy": (RICOH_COPY, "Tổng copy Ricoh"),
    "fax": (RICOH_FAX, "Tổng trang fax in Ricoh"),
}


class RicohSnmpError(ConnectionError):
    """Safe connection diagnostic shown in the Home Assistant config flow."""

    def __init__(self, code: str, details: str) -> None:
        self.code = code
        super().__init__(details)


def _classify_snmp_error(details: str) -> str:
    """Classify common SNMPv3 reports; not all agents give specific failures."""
    lowered = details.lower().replace(' ', '').replace('_', '')
    if any(term in lowered for term in ('unknowncontext', 'contextnamemismatch', 'nossuchcontext')):
        return 'invalid_context'
    if any(term in lowered for term in ('unknownusername', 'wrongdigest', 'authenticationfailure', 'usmstatswrongdigests',
                                        'unsupportedseclevels', 'decryptionerror', 'notintimewindow', 'unknownsecurityname')):
        return 'auth_failed'
    if any(term in lowered for term in ('authorizationerror', 'noaccess', 'notinview')):
        return 'no_access'
    if any(term in lowered for term in ('timeout', 'noresponse', 'requesttimedout', 'transporterror', 'socketerror')):
        return 'timeout'
    return 'snmp_error'


class RicohSnmpClient:
    """Single remote SNMP agent, with one reusable async SNMP engine."""

    def __init__(self, settings: dict[str, Any]) -> None:
        self.settings = settings
        self.engine = SnmpEngine()
        self.target = None
        self.context = (
            ContextData(contextName=settings.get(CONF_CONTEXT_NAME, DEFAULT_CONTEXT_NAME))
            if settings.get(CONF_SNMP_VERSION) == SNMP_V3
            else ContextData()
        )
        if settings.get(CONF_SNMP_VERSION) == SNMP_V3:
            auth = (USM_AUTH_HMAC192_SHA256 if settings.get(CONF_AUTH_PROTOCOL) == "SHA256"
                    else USM_AUTH_HMAC96_SHA)
            self.credentials = UsmUserData(
                settings[CONF_USERNAME],
                authKey=settings[CONF_AUTH_KEY],
                privKey=settings[CONF_PRIV_KEY],
                authProtocol=auth,
                privProtocol=USM_PRIV_CFB128_AES,
            )
        else:
            self.credentials = CommunityData(settings.get(CONF_COMMUNITY, "public"), mpModel=1)

    async def _target(self):
        if self.target is None:
            from homeassistant.const import CONF_HOST, CONF_PORT
            self.target = await UdpTransportTarget.create(
                (self.settings[CONF_HOST], int(self.settings.get(CONF_PORT, DEFAULT_PORT))),
                timeout=4.0,
                retries=2,
            )
        return self.target

    async def async_close(self) -> None:
        """Release transport sockets when unloading/retrying."""
        closer = getattr(self.engine, "close_dispatcher", None)
        if closer is not None:
            closer()

    @staticmethod
    def _numeric_oid(obj_id: Any) -> str:
        """Normalize a returned SNMP OID, even if PySNMP resolved its MIB name.

        PySNMP's default MIB lookup may turn the displayed name into e.g.
        SNMPv2-MIB::sysDescr.0.  Comparing that to our numeric constants
        silently loses successful SNMP responses.  ObjectIdentity.getOid()
        retains the numeric identity after resolution.
        """
        getter = getattr(obj_id, "getOid", None)
        if callable(getter):
            try:
                resolved = getter()
                if resolved is not None:
                    return ".".join(str(int(part)) for part in resolved)
            except Exception:
                # Some agents / mock bindings expose an already numeric name
                # without a resolved ObjectIdentity.  Fall back to its text.
                pass
        pretty = getattr(obj_id, "prettyPrint", None)
        return (pretty() if callable(pretty) else str(obj_id)).lstrip(".")

    @staticmethod
    def _convert_varbinds(varbinds) -> dict[str, str]:
        output = {}
        for obj_id, obj_value in varbinds:
            if isinstance(obj_value, (NoSuchInstance, NoSuchObject, EndOfMibView)):
                continue
            output[RicohSnmpClient._numeric_oid(obj_id)] = obj_value.prettyPrint()
        return output

    async def async_get(self, *oids: str) -> dict[str, str]:
        response = await get_cmd(
            self.engine, self.credentials, await self._target(), self.context,
            *(ObjectType(ObjectIdentity(oid)) for oid in oids),
            lookupMib=False,
        )
        error, status, index, bindings = response
        if error or status:
            raise RicohSnmpError(
                _classify_snmp_error(str(error or status)),
                f"SNMP GET {','.join(oids)}: {error or status}; error_index={index}",
            )
        return self._convert_varbinds(bindings)

    async def async_next_within(self, prefix: str) -> dict[str, str]:
        """Try one GETNEXT and keep only results beneath the requested OID root.

        Unlike an SNMP GET of an uninstantiated table root, GETNEXT can
        discover the first available row without hardcoding its index.
        """
        error, status, index, bindings = await next_cmd(
            self.engine, self.credentials, await self._target(), self.context,
            ObjectType(ObjectIdentity(prefix)),
            lookupMib=False,
        )
        if error or status:
            raise RicohSnmpError(
                _classify_snmp_error(str(error or status)),
                f"SNMP GETNEXT {prefix}: {error or status}; error_index={index}",
            )
        return {
            oid: val for oid, val in self._convert_varbinds(bindings).items()
            if oid.startswith(prefix + '.')
        }

    async def async_walk(self, prefix: str, limit: int = 10000) -> dict[str, str]:
        """BULKWALK, with GETNEXT fallback for firmware rejecting GETBULK."""
        result: dict[str, str] = {}
        target = await self._target()
        try:
            async for error, status, _index, bindings in bulk_walk_cmd(
                self.engine, self.credentials, target, self.context,
                0, 15, ObjectType(ObjectIdentity(prefix)),
                lexicographicMode=False, lookupMib=False,
            ):
                if error or status:
                    raise ConnectionError(f"SNMP BULKWALK {prefix}: {error or status}")
                result.update({oid: value for oid, value in self._convert_varbinds(bindings).items()
                               if oid.startswith(prefix + ".")})
                if len(result) >= limit:
                    break
            return result
        except Exception as exc:
            _LOGGER.debug("BULKWALK %s failed (%s); trying GETNEXT WALK", prefix, exc)
        # Older agents can support GETNEXT but not GETBULK.
        try:
            async for error, status, _index, bindings in walk_cmd(
                self.engine, self.credentials, target, self.context,
                ObjectType(ObjectIdentity(prefix)),
                lexicographicMode=False, lookupMib=False,
            ):
                if error or status:
                    raise ConnectionError(f"SNMP WALK {prefix}: {error or status}")
                result.update({oid: value for oid, value in self._convert_varbinds(bindings).items()
                               if oid.startswith(prefix + ".")})
                if len(result) >= limit:
                    break
        except Exception as exc:
            _LOGGER.debug("WALK %s unavailable: %s", prefix, exc)
        return result

    async def async_probe(self) -> None:
        """Confirm at least one permitted OID, never assume universal MIB views.

        A "no_access" SNMP response to a single OID does not mean that the
        credentials are wrong or that the entire device is inaccessible.
        """
        attempts: list[str] = []
        for label, oid in (
            ("sysDescr", SYS_DESCR),
            ("sysName", SYS_NAME),
            ("sysUpTime", SYS_UPTIME),
            ("ricohTotal", RICOH_TOTAL),
        ):
            try:
                if oid in await self.async_get(oid):
                    _LOGGER.debug("SNMP probe succeeded using %s (%s)", label, oid)
                    return
                attempts.append(f"{label}: noSuchObject/noSuchInstance")
            except RicohSnmpError as exc:
                attempts.append(f"{label}: {exc.code}")
                if exc.code != "no_access":
                    raise

        # Printer-MIB or Ricoh counter subtree may be readable even when
        # standard sysDescr/sysName or the Ricoh scalar are not exposed.
        for label, prefix in (
            ("ricohCounterTable", COUNTER_TABLE),
            ("ricohCounters", f"{RICOH_TOTAL.rsplit('.', 2)[0]}"),
            ("printerMIB", "1.3.6.1.2.1.43"),
        ):
            try:
                if await self.async_next_within(prefix):
                    _LOGGER.debug("SNMP probe succeeded using GETNEXT %s (%s)", label, prefix)
                    return
                attempts.append(f"{label}: no readable rows")
            except RicohSnmpError as exc:
                attempts.append(f"{label}: {exc.code}")
                if exc.code != "no_access":
                    raise

        details = "; ".join(attempts)
        _LOGGER.warning("SNMP credentials/context returned no readable probe OID: %s", details)
        raise RicohSnmpError(
            "no_readable_oids",
            "SNMP responded, but none of the tested standard/Ricoh/Printer-MIB OIDs "
            f"were readable. Results: {details}. Check SNMPv3 context/view permissions; "
            "also verify the firmware provides the expected OIDs.",
        )

    async def async_poll(self) -> Snapshot:
        # A single forbidden OID must not invalidate a multi-varbind GET and
        # prevent all other allowed values from being shown in Home Assistant.
        basics: dict[str, str] = {}
        for oid in (
            SYS_DESCR, SYS_NAME, SYS_UPTIME, PRINTER_ALERT_CRITICAL_EVENTS, PRINTER_ALERT_ALL_EVENTS,
            RICOH_TOTAL, RICOH_PRINT, RICOH_COPY, RICOH_FAX,
        ):
            try:
                basics.update(await self.async_get(oid))
            except RicohSnmpError as exc:
                if exc.code != "no_access":
                    raise
                _LOGGER.debug("Skipping SNMP scalar %s (no_access)", oid)
        metrics: dict[str, Metric] = {}
        for key, (oid, label) in SCALARS.items():
            count = safe_int(basics.get(oid))
            if count is not None and count >= 0:
                metrics[f"ricoh_{key}"] = Metric(
                    label, count, "tờ", "counter", {"oid": oid, "source": "Ricoh Private MIB"},
                )

        desc = basics.get(SYS_DESCR, "Ricoh IM series")
        if SYS_DESCR in basics:
            metrics["system_description"] = Metric("Mô tả thiết bị", desc, kind="diagnostic", attributes={"oid": SYS_DESCR})
        if SYS_NAME in basics:
            metrics["system_name"] = Metric("Tên máy (SNMP)", basics[SYS_NAME], kind="diagnostic", attributes={"oid": SYS_NAME})
        up = safe_int(basics.get(SYS_UPTIME))
        if up is not None:
            metrics["uptime"] = Metric("Thời gian hoạt động SNMP", up // 100, "s", "measurement", {"oid": SYS_UPTIME})

        # This is the crucial part: discover *all* columns, all rows, and all
        # counter types, rather than hardcode counter indices for one model.
        counter_rows = await self.async_walk(COUNTER_TABLE)
        metrics.update(parse_counters(counter_rows))
        metrics.update(make_dashboard_metrics(metrics))
        metrics["counters_discovered"] = Metric(
            "Số counter Ricoh phát hiện", sum(k.startswith("ricoh_counter_") for k in metrics),
            "counter", "diagnostic", {"table_root": COUNTER_TABLE},
        )

        # Ricoh private toner levels, notably more useful for Ricoh than
        # blindly assuming the Printer-MIB standard toner table is correct.
        toner_values = await self.async_walk(RICOH_TONER)
        toner_labels = {"1": "đen K", "2": "cyan C", "3": "magenta M", "4": "yellow Y"}
        for oid, text in toner_values.items():
            index = oid[len(RICOH_TONER) + 1:] if oid.startswith(RICOH_TONER + ".") else ""
            value = safe_int(text)
            if not index or value is None:
                continue
            if value == -100:  # Ricoh MIB: near empty (not an exact 0% reading).
                reading = None
            elif 0 <= value <= 100:
                reading = value
            else:
                reading = None
            metrics[f"ricoh_toner_{index.replace('.', '_')}"] = Metric(
                f"Toner Ricoh {toner_labels.get(index, '#' + index)}",
                reading, "%", "percent",
                {"oid": oid, "raw_value": value, "near_empty": value == -100,
                 "note": "-100 means near empty; percentage unknown" if value == -100 else ""},
            )

        # Standard Printer MIB: physical marker life and input paper trays.
        markers = await self.async_walk(PRINTER_MARKER_LIFE, 128)
        for oid, text in markers.items():
            value = safe_int(text)
            index = oid[len(PRINTER_MARKER_LIFE) + 1:] if oid.startswith(PRINTER_MARKER_LIFE + ".") else ""
            if index and value is not None and value >= 0:
                metrics[f"marker_life_{index.replace('.', '_')}"] = Metric(
                    f"Marker life count [{index}]", value, "lượt", "counter", {"oid": oid},
                )

        paper = parse_table_rows(await self.async_walk(PRINTER_INPUT_ROOT), PRINTER_INPUT_ROOT)
        for index, row in paper.items():
            # RFC 3805 prtInputTable: col 9 capacity, 10 current, 13 name.
            level, capacity = safe_int(row.get(10)), safe_int(row.get(9))
            tray_name = (row.get(13) or f"Khay {index}").strip() or f"Khay {index}"
            details = {"index": index, "capacity": capacity, "paper_name": row.get(12), "status_code": safe_int(row.get(11)),
                       "oid": f"{PRINTER_INPUT_ROOT}.10.{index}"}
            if level is not None and level >= 0:
                metrics[f"paper_level_{index.replace('.', '_')}"] = Metric(
                    f"Giấy {tray_name}", level, "tờ", "measurement", details,
                )
            if capacity is not None and capacity > 0:
                metrics[f"paper_capacity_{index.replace('.', '_')}"] = Metric(
                    f"Sức chứa {tray_name}", capacity, "tờ", "diagnostic",
                    {"index": index, "oid": f"{PRINTER_INPUT_ROOT}.9.{index}"},
                )

        supply_raw = await self.async_walk(PRINTER_SUPPLIES_ROOT)
        metrics.update(parse_toner_supplies(supply_raw))
        supplies = parse_table_rows(supply_raw, PRINTER_SUPPLIES_ROOT)
        for index, row in supplies.items():
            # RFC 3805 prtMarkerSuppliesTable: 6 description, 8 max, 9 level.
            level, capacity = safe_int(row.get(9)), safe_int(row.get(8))
            supply_name = (row.get(6) or f"#{index}").strip()
            if level is None:
                continue
            if capacity is not None and capacity > 0 and 0 <= level <= capacity:
                # Display as a percent only when actual capacity is meaningful.
                metrics[f"standard_supply_{index.replace('.', '_')}"] = Metric(
                    f"Vật tư Printer MIB {supply_name}", round(level * 100 / capacity, 1),
                    "%", "percent", {"raw_level": level, "max_capacity": capacity,
                                      "oid": f"{PRINTER_SUPPLIES_ROOT}.9.{index}",
                                      "note": "Printer MIB values may be unreliable on Ricoh; compare with Ricoh toner"},
                )

        # Current Printer-MIB alerts (critical/warning) and cover statuses.
        # Historical counts in prtGeneralEntry 18/19 only indicate how many
        # alerts have occurred since boot, not the number currently active.
        alert_raw = await self.async_walk(PRINTER_ALERT_ROOT, 500)
        cover_raw = await self.async_walk(PRINTER_COVER_ROOT, 128)
        console_raw = await self.async_walk(PRINTER_CONSOLE_TEXT, 30)
        hr_raw = await self.async_walk(HR_PRINTER_ROOT, 32)
        metrics.update(parse_printer_faults(alert_raw, cover_raw, console_raw, hr_raw, basics))
        if not any((basics, counter_rows, toner_values, markers, paper, supplies, alert_raw, cover_raw, console_raw, hr_raw)):
            raise RicohSnmpError(
                "no_readable_oids",
                "All configured SNMP OID branches returned no readable values. "
                "Verify the SNMPv3 MIB view and context on the printer.",
            )
        return Snapshot(metrics, desc)
