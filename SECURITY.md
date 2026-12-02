# Security policy

This integration makes SNMP read-only requests. Use SNMPv3 with privacy where practical; otherwise restrict SNMPv2c to a trusted LAN and read-only community and limit manager addresses. Never expose UDP/161 to the Internet.

Do not post passwords, authentication/privacy keys or community strings in an issue. Redact private details in diagnostics. To report a sensitive security issue, contact the repository maintainer through GitHub without posting secrets in a public issue.

Frontend files are public resources inside Home Assistant and must not contain credentials.
