# Mask secrets before logging (Python)

A small, dependency-free Python module that masks secrets in an event **before** a collector writes it to a log file, a SIEM feed (Wazuh reads JSON lines well) or a webhook. The key stays and only the value becomes `[REDACTED]`, so a reviewer can still see that a password or client secret was set or changed, without seeing it.

Write-up: [Keeping secrets out of logs and automation run history](https://www.ctrlaltupgrade.com/blog/secrets-in-logs-and-run-history/).

## What it masks
- **By key name**, at any depth (nested dicts, lists): `secret`, `password`, `token`, `credential`, `cookie`, `jwt`, `bearer` anywhere in the name; `key` and `auth` unless the name only describes a key or sign-in (`keyId`, `apiKeyName`, `authenticationMethod`); `otp`, `pin`, `recovery` as whole words (so `mapping` is kept).
- **Name/value pairs** such as `{"Name": "password", "Value": "..."}`.
- **JSON inside a string** (parsed, masked, stored back as a string).
- **Value patterns in any text**: JWTs, `Bearer` and `Basic` credentials, PEM blocks, `user:password@` in URLs, and `password=...` style pairs in error messages and query strings.

Empty and null values are left as they are. The rules lean towards masking: a masked harmless value (a `passwordLastSet` date, say) costs a little detail; a missed secret leaks.

## Use
```python
from mask_secrets import redact

count = [0]
safe_event = redact(event, count)   # count[0] = values masked; worth logging in your health output
```
Or as a filter over JSON lines: `python3 mask_secrets.py < events.json > events.masked.json`.

Mask **before** you cut long values short: a JSON string that has been truncated can't be parsed, so only the text patterns would catch what's inside it.

## Test
`python3 -I test_mask_secrets.py` (made-up values only). Add your own source's real key names (names only, never values) to the tests to see what gets masked and what is kept.

## Things to check
- Masking stops **new** copies. Secrets already written to logs, indexes or backups are still there; decide whether to rotate them, scrub them or let retention age them out.
- Tune `SECRET_WORDS` and `SAFE_NAMES` to your source. Look at a names-only list of what gets masked in the first week.
- This is a safety net, not a substitute for not logging secrets in the first place.
