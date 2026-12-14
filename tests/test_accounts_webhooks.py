import hashlib
import hmac
import unittest
from unittest.mock import patch
from accounts_webhooks import verify_signature

class WebhookTests(unittest.TestCase):
    def test_diagnostic_is_temporary_redacted_and_keeps_rejecting(self):
        now = 1797251979
        data_id, request_id = "PrivateDataId", "PrivateRequestId"
        digest = "a" * 64
        signature = f"ts={now * 1000},v1={digest}"
        env = {
            "RENDER_SERVICE_ID": "srv-dc7j1hmtlv9c738h5k0g",
            "ESTOA_MP_MODE": "sandbox",
            "ESTOA_WEBHOOK_PREVIEW": "true",
            "ESTOA_MP_WEBHOOK_DIAGNOSTIC_UNTIL": str(now + 600),
            "ESTOA_MP_WEBHOOK_SECRET": " private-fixture ",
        }
        with patch.dict("os.environ", env), self.assertLogs("accounts_webhooks", "INFO") as captured:
            self.assertFalse(verify_signature(data_id, request_id, signature, now))
        output = "\n".join(captured.output)
        for expected in ("HMAC mismatch", "'secret_outer_whitespace': True",
                         "'data_id_lowercased': True", "'timestamp_units': 'ms'",
                         "'timestamp_window': 'in_window'"):
            self.assertIn(expected, output)
        for value in (data_id, data_id.lower(), request_id, digest, str(now * 1000), "private-fixture"):
            self.assertNotIn(value, output)

        for override in (
            {"RENDER_SERVICE_ID": "different-service"},
            {"ESTOA_MP_MODE": "production"},
            {"ESTOA_WEBHOOK_PREVIEW": "false"},
            {"ESTOA_MP_WEBHOOK_DIAGNOSTIC_UNTIL": str(now)},
            {"ESTOA_MP_WEBHOOK_DIAGNOSTIC_UNTIL": str(now + 1801)},
            {"ESTOA_MP_WEBHOOK_DIAGNOSTIC_UNTIL": "invalid"},
        ):
            with self.subTest(override=override), patch.dict("os.environ", env | override), self.assertLogs(
                "accounts_webhooks", "INFO"
            ) as captured:
                self.assertFalse(verify_signature(data_id, request_id, signature, now))
            self.assertNotIn("Sandbox webhook diagnostic", "\n".join(captured.output))

    @patch.dict("os.environ",{"ESTOA_MP_WEBHOOK_SECRET":"test-only-secret"})
    def test_signature(self):
        ts="1800000000"
        digest=hmac.new(b"test-only-secret",f"id:abc;request-id:req-1;ts:{ts};".encode(),hashlib.sha256).hexdigest()
        sig=f"ts={ts},v1={digest}"
        self.assertTrue(verify_signature("ABC","req-1",sig,now=int(ts)))
        self.assertFalse(verify_signature("other","req-1",sig,now=int(ts)))
        self.assertFalse(verify_signature("ABC","req-2",sig,now=int(ts)))
        self.assertFalse(verify_signature("ABC","req-1",sig,now=int(ts)+301))
        self.assertFalse(verify_signature("ABC","req-1",sig+",ts="+ts,now=int(ts)))
        self.assertFalse(verify_signature("ABC","req-1","",now=int(ts)))

    @patch.dict("os.environ", {"ESTOA_MP_WEBHOOK_SECRET": "sandbox-unit-fixture"})
    def test_millisecond_subscription_manifest(self):
        data_id = "e7ddad4aa5054842a3878aafb5fd33ef"
        # Independent fixture generated with Node crypto over the documented manifest.
        ts = "1796322476929"
        digest = "010d18bbcbad64049e6dab38b5508276b0488f6430a55fc56fcd6e2513812f05"
        signature = f"v1 = {digest}, ts = {ts}"
        now = 1796322476.929
        self.assertTrue(verify_signature(data_id, "Case-123", signature, now))
        self.assertFalse(verify_signature(data_id, "case-123", signature, now))
        self.assertFalse(verify_signature(data_id, "Case-123", signature, now + 301))
        with patch.dict("os.environ", {"ESTOA_MP_WEBHOOK_SECRET": "another-fixture"}):
            self.assertFalse(verify_signature(data_id, "Case-123", signature, now))
