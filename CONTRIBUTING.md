# Contributing

Please open an issue before submitting a large change. Bugs should include the Home Assistant version, integration version, device model and a **redacted** diagnostic/log excerpt. Never include passwords, SNMP auth/privacy keys, community strings or real public IPs.

Run the local tests before opening a PR:

```bash
python -m unittest discover -s tests -v
node --check custom_components/ricoh_im4500/www/ricoh-im-c4500-card.js
node tests/test_card.cjs
```

When changing a field mapping, include an anonymized SNMP sample or a fixture. For UI changes, confirm both light and dark themes. Avoid blocking the Home Assistant event loop and preserve stable entity unique IDs.
