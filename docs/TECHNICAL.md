# Ricoh IM C4500 Full Monitoring – Home Assistant

Custom integration for Ricoh IM C4500 / IM 4500. **v0.3.1**, based on the verified working v0.1.7 SNMP parser. Bundles a responsive Lovelace dashboard card, a separate alerts card, and a six-counter card, plus manual quota card; no additional card store install needed.

> Community project, not an official Ricoh or Home Assistant product. Compatibility confirmed by parsing real user-supplied SNMP data; **live installation of v0.3.1 has not yet been tested on the printer or latest HA runtime**.

## Functions

- Keep the original 307 dynamically discovered Ricoh private-MIB counters, plus status, paper tray data, and printer supplies available on the device.
- Additional six pinned counter sensors, directly matching the printed Counter report:

  | Dashboard value | SNMP source / formula | Sample printed report |
  | --- | --- | ---: |
  | Copy Color | `Copy Total - Copy B&W` (types 200 - 201) | 18,077 |
  | Copy B&W | `Counter:Copy:Black & White` (type 201) | 71,971 |
  | Printer Color | `Printer Total - Printer B&W` (types 400 - 401) | 323,964 |
  | Printer B&W | `Counter:Print:Black & White` (type 401) | 102,167 |
  | Color Total | `Total Prints: Color` (type 608, observed row .9.21) | **342,041** |
  | B&W Total | `Total Prints: Black & White` (type 609, observed row .9.22) | **174,138** |

  The two report totals are direct device values. The older `Copy Full Color + Print Full Color` calculation was wrong because it excluded single/two-color pages. Per-function color counters use total minus B&W. The extra `counter_report_consistency` diagnostic checks that both totals sum to Machine Total.
