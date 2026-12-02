# Changelog

## 0.3.0 — 2026-12-02

- Thẻ Lovelace thứ tư: nhập ngày chốt và tổng counter tích lũy đen trắng/màu ngay trên Dashboard.
- Hai bộ đếm phát sinh theo kỳ chốt thủ công; không auto reset ngày 1.
- Lịch sử 36 kỳ, sửa mốc khi nhập sai, nút điền counter hiện tại.
- Persistent Notification tại 2.000/450 và hạn mức 2.500/500; chống lặp qua restart.
- Lưu dữ liệu qua HA Store, dịch vụ `ricoh_im4500.set_closing_counters`, sensor và binary sensor mới.
- Giữ nguyên SNMP v0.1.7, mực, trạng thái máy, 6 counter và thẻ cũ.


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
