# Ricoh IM C4500 Full Monitoring – Home Assistant

Custom integration for Ricoh IM C4500 / IM 4500. **v0.3.0**, based on the verified working v0.1.7 SNMP parser. Bundles a responsive Lovelace dashboard card, a separate alerts card, and a six-counter card, plus manual quota card; no additional card store install needed.

> Community project, not an official Ricoh or Home Assistant product. Compatibility confirmed by parsing real user-supplied SNMP data; **live installation of v0.3.0 has not yet been tested on the printer or latest HA runtime**.

## Functions

- Keep the original 307 dynamically discovered Ricoh private-MIB counters, plus status, paper tray data, and printer supplies available on the device.
- Additional six pinned counter sensors, directly matching the printed Counter report:

  | Dashboard value | SNMP row type | Sample printed report |
  | --- | --- | ---: |
  | Copy màu / Copier:Color | `Counter:Copy:Full Color` | 18,077 |
  | Copy B&W / Copier:B & W | `Counter:Copy:Black & White` | 71,971 |
  | Printer màu / Printer:Color | `Counter:Print:Full Color` | 323,964 |
  | Printer B&W / Printer:B & W | `Counter:Print:Black & White` | 102,167 |
  | Tổng màu / Color Total | **Copy màu + Printer màu** | **342,041** |
  | Tổng B&W / B & W Total | **Copy B&W + Printer B&W** | **174,138** |

  These six sample numbers are from the user photo, **not hardcoded**. Each live poll calculates from the actual Ricoh table. Missing source values remain unavailable; no substitutions. Totals do not include fax/other specialized counters, matching this particular printed report.
- Toner: K/C/M/Y percentages; waste-toner available capacity when exposed by SNMP; low-toner sensor.
- Faults: active Printer-MIB alerts with descriptions, codes, critical/warning severity, paper jams, empty paper, cover-open signals, Host Resources error bits when readable. **SCxxx Ricoh service codes can only be shown if the firmware exposes them via SNMP.** Historical event count is not the active fault count.
- Stable original counter entity IDs; OID, raw values and counter type remain in attributes.
- Integrated original printer icon (`brand/`), 10 vector icons (`www/icons/`), light/dark logo variants.
- HACS/Marketplace compatible repository structure (publication requires your real GitHub repository details; see below).

## Requirements

- Home Assistant **2026.3 or newer** for the bundled local brand icons. Designed with HA 2026.11/2026.12 Marketplace conventions in mind; not runtime-tested against those releases.
- SNMP enabled on printer: UDP port 161 accessible **from the Home Assistant host**.
- For the user's IM C4500: SNMPv2c `public` on a trusted LAN was confirmed working; SNMPv3 SHA1/AES128 (`GWNCS` context) is also supported by the code but must be tested independently on the device.
- No SNMP SET, no remote cloud, no CDN dependency, no JS framework bundle, no background thread.

## Manual installation (keep your current working entry)

1. Back up `/config/custom_components/ricoh_im4500/` and the Home Assistant configuration.
2. From this ZIP, copy **only** the entire `custom_components/ricoh_im4500/` folder into `/config/custom_components/ricoh_im4500/` (overwrite all files). Do not remove your existing configuration entry.
3. Fully restart Home Assistant; verify `manifest.json` reports version `0.3.0`.
4. Go to **Settings → Devices & services → Ricoh IM C4500 Full Monitoring**. Your existing v0.1.7 device should remain, with additional `summary_*` sensors. If not configured, add via the UI, enter IP, SNMP version, community or v3 credentials.
5. Go to a Dashboard → **Edit dashboard → Add card** → search **Ricoh IM C4500**. Pick **Overview**, **Alerts**, or **Counters**. The card editor lets you select host/IP, display mode, color theme, title and section visibility.
6. Hard refresh the browser (Ctrl+Shift+R) after installing/updating the card.

### Auto-register Lovelace resource

In Lovelace **Storage mode** (normal UI-managed dashboards), the integration serves `/ricoh-im-c4500/ricoh-im-c4500-card.js` and *attempts once per HA run* to add/update its module resource. The resource load is deferred and failure does **not** fail the SNMP integration. Existing unrelated resources are preserved (collection loaded before editing).

If you use **YAML resource mode**, or automatic registration cannot run, add this resource yourself:

```yaml
lovelace:
  resource_mode: yaml
  resources:
    - url: /ricoh-im-c4500/ricoh-im-c4500-card.js?v=0.2.0
      type: module
```

For an ordinary Storage dashboard, use **Settings → Dashboards → ⋮ → Resources → Add resource**, enter URL above, choose **JavaScript module**. Do **not** add the same resource twice.

### Card YAML examples

**All-in-one**:

```yaml
type: custom:ricoh-im-c4500-card
title: Ricoh IM C4500
host: 192.168.1.50
view: all
appearance: auto
show_faults: true
show_counter: true
show_toner: true
```

**Separate alert card**:

```yaml
type: custom:ricoh-im-c4500-alerts
title: Cảnh báo Ricoh
host: 192.168.1.50
```

**Six-counter card**:

```yaml
type: custom:ricoh-im-c4500-counters
host: 192.168.1.50
```

If multiple Ricoh printers exist, choose an explicit `host` in the visual editor. If omitted, the first detected printer is shown. All card data comes from entity states and never triggers SNMP requests.

## Performance and reliability

- Startup: the integration registers platforms, **then starts the first full SNMP poll in a background task** instead of waiting for all ~3,000 OID values during startup. Sensors may show `unavailable` briefly until the initial scan returns. A failure marks the coordinator unavailable; it is not converted into a false `Ready` reading.
- Default poll is every **300 s**; edit in **Settings → Devices & services → Ricoh → Configure**. The card has no additional polling interval or timer.
- v0.1.7 read-only PySNMP GET/GETNEXT OID numeric-normalization fix is preserved. The current parser still scans counters dynamically for firmware variance.
- `Logger: custom_components.ricoh_im4500` logs each failure with error class and detail, and writes time/counter count at DEBUG level. Fault transitions are logged. Credentials are never included in integration logs or downloadable diagnostics.
- **Settings → Devices & services → Ricoh → Download diagnostics** exports sanitized config, the most recent metric values, metric OIDs, active errors and categories for debugging.
- Changing `poll_interval` triggers a config-entry reload, not a full HA restart.

To enable verbose diagnostics temporarily in `configuration.yaml`:

```yaml
logger:
  default: warning
  logs:
    custom_components.ricoh_im4500: debug
```

Turn debug off after the issue is resolved. Do not publish full diagnostic files without reviewing IPs and model details.

## Error behavior

- An active critical error shows an alert panel with SNMP message and numeric code where available.
- Warnings and low toner are distinguished from critical faults; warning state may be displayed separately.
- If none of the relevant fault OIDs can be read, the UI says **Chưa xác minh**, not **Bình thường**. If the device disconnects, Home Assistant entities become unavailable.
- The report is **polled**; there is no instant SNMP TRAP listener. Use an interval of 60–120 s for faster alerts (extra network work).

## Marketplace / HACS preparation

Home Assistant 2026.11 includes **Marketplace** (successor to HACS), and both use `hacs.json` and this directory convention. This repository is suitable for adding as a **custom Marketplace/HACS repository**; catalog inclusion is a separate review process.

1. Create a **public GitHub repository**; copy the contents of this ZIP to the repository root.
2. Keep `documentation`, `issue_tracker` and `codeowners` pointing to this repository. Keep one integration directory only.
3. Upload the version as a commit/release and verify `hacs.json`, repository topics, README and GitHub Issues.
4. Install as a **custom repository** in Settings → Marketplace (HA 2026.11+) or HACS on older HA. Publication to the **public catalog** requires review/acceptance by the catalog maintainers.
5. Use Marketplace/HACS verification actions after publishing; local unit tests are not an official compliance certification.

Do **not** create a separate Marketplace plugin repository for the card: this integration serves/registers it itself. The standalone 10 SVG icons are included as optional assets and don't affect polling.

## Tests

```bash
python -m unittest discover -s tests -v
node --check custom_components/ricoh_im4500/www/ricoh-im-c4500-card.js
node tests/test_card.cjs
```

Tests cover the six printed values, the source mapping, missing data, toner handling, alerts and escaping of remote alert text. Actual Home Assistant/browser hardware E2E testing remains necessary.

## Security

SNMPv2c does not encrypt credentials or device state; use SNMPv3 when possible or restrict community to read-only, configured manager IP, and trusted VLAN. Never expose UDP 161 to the public Internet. Credentials stored by Home Assistant's config-entry system are not shown in diagnostics. Bundled frontend assets contain no passwords.

---

Icon artwork is an original visual asset, **not an official Ricoh trademark or logo**.

### Thẻ chỉ xuất hiện khi máy lỗi

Use the built-in `conditional` card (example: `examples/only_when_error.yaml`) with the real `binary_sensor` entity ID for **Máy in đang lỗi** as its condition. This hides the separate alert card when the printer reports `off`. For connectivity/unknown-state monitoring, keep an always-visible overview card as well.
