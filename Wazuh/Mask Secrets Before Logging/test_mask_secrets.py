"""Tests with made-up values only. Run: python3 -I test_mask_secrets.py"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mask_secrets import REDACTED, is_secret_name, redact  # noqa: E402

FAKE = "fake-Secret-123"
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ4In0.c2lnbmF0dXJl"


class Names(unittest.TestCase):
    def test_secret_names(self):
        for n in ("clientSecret", "password", "api_key", "x-api-key", "Authorization", "refreshToken",
                  "privateKey", "userPIN", "otp", "recoveryCodes", "auth", "key"):
            self.assertTrue(is_secret_name(n), n)

    def test_harmless_names(self):
        for n in ("clientId", "keyId", "apiKeyName", "authenticationMethod", "author", "mapping", "shipping",
                  "keyboardLayout", "username", "pinned"):
            self.assertFalse(is_secret_name(n), n)


class Redact(unittest.TestCase):
    def run_redact(self, obj):
        count = [0]
        out = redact(obj, count)
        return out, count[0]

    def test_keys_kept_values_masked(self):
        out, n = self.run_redact({"clientId": "abc", "clientSecret": FAKE, "nested": [{"password": FAKE}]})
        self.assertEqual(out, {"clientId": "abc", "clientSecret": REDACTED, "nested": [{"password": REDACTED}]})
        self.assertEqual(n, 2)

    def test_empty_values_kept(self):
        out, n = self.run_redact({"password": "", "token": None})
        self.assertEqual(out, {"password": "", "token": None})
        self.assertEqual(n, 0)

    def test_name_value_pairs(self):
        out, _ = self.run_redact({"Name": "password", "Value": FAKE})
        self.assertEqual(out, {"Name": "password", "Value": REDACTED})

    def test_json_in_string(self):
        out, _ = self.run_redact({"config": json.dumps({"apiKey": FAKE, "region": "x"})})
        self.assertNotIn(FAKE, out["config"])
        self.assertIn('"region":"x"', out["config"])

    def test_value_patterns(self):
        text = (f"Authorization: Bearer {FAKE} jwt={JWT} url=https://svc:{FAKE}@example.org/x "
                "password=hunter2 Basic dXNlcjpwYXNz and basic information")
        out, _ = self.run_redact({"note": text})
        for leaked in (FAKE, JWT, "hunter2", "dXNlcjpwYXNz"):
            self.assertNotIn(leaked, out["note"])
        self.assertIn("basic information", out["note"])
        self.assertIn("https://svc:", out["note"])

    def test_pem_block(self):
        pem = "-----BEGIN PRIVATE KEY-----\nMIIfake\n-----END PRIVATE KEY-----"
        out, _ = self.run_redact({"detail": "cert " + pem})
        self.assertEqual(out["detail"], "cert " + REDACTED)

    def test_nothing_to_mask_is_unchanged(self):
        event = {"user": "someone", "action": "signIn", "extra": {"zipCode": "12345"}}
        out, n = self.run_redact(event)
        self.assertEqual(out, event)
        self.assertEqual(n, 0)


if __name__ == "__main__":
    unittest.main()
