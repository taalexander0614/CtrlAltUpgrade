"""Mask secrets in an event before you write it to a log, a SIEM feed or a webhook.

Use it in any collector that turns API records into JSON lines for Wazuh (or any log pipeline):

    from mask_secrets import redact
    count = [0]
    event = redact(event, count)      # a copy, with secret values replaced by "[REDACTED]"

The key stays and only the value is replaced, so a reviewer can still see that a secret was set or
changed, without seeing it. Empty and null values are kept, so "was it set?" stays visible.

The rules lean towards masking: a masked harmless value costs a little detail, a missed secret leaks.
Tune SECRET_WORDS and SAFE_NAMES to the key names your own source uses.
"""
import base64
import binascii
import json
import re

REDACTED = "[REDACTED]"

# A key name is compared lowercased with spaces, "_", "-" and "." removed ("client_Secret" -> "clientsecret").
# Any of these inside the name masks the value.
SECRET_WORDS = ("secret", "password", "passwd", "passphrase", "passcode", "pwd", "token", "credential",
                "cookie", "jwt", "bearer")
# These mask too, unless the whole name is in SAFE_NAMES (names that describe a key or a sign-in without holding one).
WEAK_WORDS = ("key", "auth")
SAFE_NAMES = re.compile(
    r"^(?:[a-z0-9]*key(?:id|ids|name|names|type|types|alias|label)"
    r"|keyboard[a-z0-9]*|keywords?|author|authors|authority|authenticated"
    r"|auth(?:n|entication)?(?:method|methods|type|level|provider|source))$")
# Short words that are also parts of harmless names ("pin" in "mapping") only count as whole words.
WHOLE_WORDS = ("otp", "totp", "pin", "recovery")

# Value patterns, masked wherever they appear in a string.
JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]*){2,4}")
BEARER_RE = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}")
BASIC_RE = re.compile(r"(?i)\b(basic)\s+([A-Za-z0-9+/]{6,}={0,2})(?![A-Za-z0-9+/=])")
PEM_RE = re.compile(r"-----BEGIN [A-Z0-9 ]+-----(?:(?!-----END ).)*(?:-----END [A-Z0-9 ]+-----|$)", re.S)
URL_CRED_RE = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://[^\s/:@]+:)([^\s/@]+)@")
KV_RE = re.compile(r"(?<![A-Za-z0-9_.-])([A-Za-z][A-Za-z0-9_.-]*)(\s*=\s*)(\"[^\"]*\"|'[^']*'|[^\s&,;'\"]+)")


def _words(name):
    """'recoveryCodes' -> ['recovery', 'codes']; 'user_PIN' -> ['user', 'pin']."""
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(name))
    return [w for w in re.split(r"[^A-Za-z0-9]+", s.lower()) if w]


def is_secret_name(name):
    n = re.sub(r"[\s_.\-]", "", str(name)).lower()
    if any(w in n for w in SECRET_WORDS):
        return True
    if any(w in n for w in WEAK_WORDS):
        return not SAFE_NAMES.match(n)
    return any(w in WHOLE_WORDS for w in _words(name))


def _basic_sub(m):
    b = m.group(2)
    try:
        decoded = base64.b64decode(b + "=" * (-len(b) % 4), validate=True)
    except (ValueError, binascii.Error):
        return m.group(0)
    # Only mask when it really is user:password, so "basic information" is kept.
    return m.group(1) + " " + REDACTED if b":" in decoded else m.group(0)


def _kv_sub(m):
    name, sep, val = m.groups()
    if not is_secret_name(name) or val.strip("\"'") in ("", REDACTED):
        return m.group(0)
    q = val[0] if val[:1] in ("'", '"') else ""
    return name + sep + q + REDACTED + q


def scrub_text(s, count=None):
    """Mask PEM blocks, JWTs, Bearer/Basic credentials, user:password@ in URLs and secret=value pairs."""
    new = PEM_RE.sub(REDACTED, s)
    new = JWT_RE.sub(REDACTED, new)
    new = BEARER_RE.sub("Bearer " + REDACTED, new)
    new = BASIC_RE.sub(_basic_sub, new)
    new = URL_CRED_RE.sub(lambda m: m.group(1) + REDACTED + "@", new)
    new = KV_RE.sub(_kv_sub, new)
    if count is not None and new != s:
        count[0] += 1
    return new


def _mask(v, count):
    if v is None or v == "" or v == REDACTED:
        return v
    count[0] += 1
    return REDACTED


PAIR_LABELS = ("key", "name", "attributename")
PAIR_VALUES = ("value", "attributevalue")


def redact(obj, count, depth=0):
    """Return a copy of obj with secret values masked. count is a one-item list, +1 per masked value."""
    if depth > 20:
        return _mask(obj, count)
    if isinstance(obj, dict):
        # Name/value pairs such as {"Name": "password", "Value": "..."}: the label names the secret.
        pair_secret = any(str(k).lower() in PAIR_VALUES for k in obj) and any(
            str(k).lower() in PAIR_LABELS and isinstance(v, str) and is_secret_name(v) for k, v in obj.items())
        out = {}
        for k, v in obj.items():
            if (pair_secret and str(k).lower() in PAIR_VALUES) or is_secret_name(k):
                out[k] = _mask(v, count)
            else:
                out[k] = redact(v, count, depth + 1)
        return out
    if isinstance(obj, list):
        return [redact(v, count, depth + 1) for v in obj]
    if isinstance(obj, str):
        # JSON held inside a string: mask inside it and keep it a string.
        if obj.lstrip()[:1] in ("{", "["):
            try:
                parsed = json.loads(obj)
            except ValueError:
                parsed = None
            if isinstance(parsed, (dict, list)):
                before = count[0]
                masked = redact(parsed, count, depth + 1)
                if count[0] != before:
                    return json.dumps(masked, separators=(",", ":"))
        return scrub_text(obj, count)
    return obj


if __name__ == "__main__":
    # Filter JSON lines: python3 mask_secrets.py < events.json > events.masked.json
    import sys
    total = [0]
    for line in sys.stdin:
        line = line.strip()
        if line:
            print(json.dumps(redact(json.loads(line), total), separators=(",", ":")))
    print(f"masked {total[0]} value(s)", file=sys.stderr)
