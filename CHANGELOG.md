# Changelog

## 0.2.0 — 2026-12-02

- Three Lovelace cards (overview, alerts, six counters), visual editor and auto resource registration where possible.
- Local brand icon and light/dark logo assets.
- Six summary counters from raw Ricoh private-MIB values.
- Deferred first SNMP scan, options, sanitized diagnostics and logging.
- Preserves SNMP client behavior validated in 0.1.7.
- Repository packaging for Home Assistant Marketplace/HACS.

## 0.1.7

- Fixed OID normalization for PySNMP and `no_readable_oids` false negatives in tested conditions.
- Preserved toner, Ricoh counters and Printer-MIB alerts.
