import hashlib
import hmac
import time
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from accounts_webhook_routes import build_webhook_router

class WebhookRouteTests(unittest.TestCase):
    headers = {"x-request-id": "req-1", "x-signature": "fixture"}

    def setUp(self):
        app=FastAPI()
        app.include_router(build_webhook_router())
        self.client=TestClient(app)
    @patch.dict("os.environ",{"ESTOA_MP_MODE":"production","ESTOA_WEBHOOK_PREVIEW":"true"})
    def test_production_blocked(self):
        self.assertEqual(self.client.post("/payments/webhook?data.id=abc").status_code,404)
    @patch.dict("os.environ",{"ESTOA_MP_MODE":"sandbox","ESTOA_WEBHOOK_PREVIEW":"true"})
    @patch("accounts_webhook_routes.receive_notification",return_value="duplicate")
    def test_duplicate_acknowledged(self,mock):
        self.assertEqual(self.client.post("/payments/webhook?data.id=abc",headers=self.headers).status_code,200)
        mock.assert_called_once_with("abc", "req-1", "fixture")
    @patch.dict("os.environ",{"ESTOA_MP_MODE":"sandbox","ESTOA_WEBHOOK_PREVIEW":"true"})
    @patch("accounts_webhook_routes.receive_notification",side_effect=PermissionError)
    def test_invalid_signature(self,mock):
        self.assertEqual(self.client.post("/payments/webhook?data.id=abc",headers=self.headers).status_code,401)
        mock.assert_called_once()

    @patch.dict("os.environ", {"ESTOA_MP_MODE": "sandbox", "ESTOA_WEBHOOK_PREVIEW": "true"})
    @patch("accounts_webhook_routes.receive_notification")
    def test_missing_or_duplicated_signed_headers(self, receive):
        for headers in ([], list(self.headers.items()) + [("x-request-id", "req-2")],
                        list(self.headers.items()) + [("x-signature", "other")]):
            with self.subTest(headers=headers):
                self.assertEqual(self.client.post("/payments/webhook?data.id=abc", headers=headers).status_code, 401)
        receive.assert_not_called()

    @patch.dict("os.environ", {"ESTOA_MP_MODE": "sandbox", "ESTOA_WEBHOOK_PREVIEW": "true",
                              "RENDER_SERVICE_ID": "srv-dc7j1hmtlv9c738h5k0g"})
    def test_diagnostic_logs_header_counts_and_preserves_http_401(self):
        expiry = str(int(time.time()) + 600)
        with patch.dict("os.environ", {"ESTOA_MP_WEBHOOK_DIAGNOSTIC_UNTIL": expiry}), self.assertLogs(
            "accounts_webhooks", "INFO"
        ) as captured:
            response = self.client.post("/payments/webhook?data.id=private-probe", headers={"x-request-id": "private-header"})
        self.assertEqual(response.status_code, 401)
        self.assertIn("data_id_count=1 request_id_count=1 signature_count=0", captured.output[0])
        self.assertNotIn("private-", captured.output[0])
    @patch.dict("os.environ",{"ESTOA_MP_MODE":"sandbox","ESTOA_WEBHOOK_PREVIEW":"true"})
    def test_ambiguous_resource(self):
        self.assertEqual(self.client.post("/payments/webhook?data.id=a&data.id=b").status_code,400)

    @patch.dict("os.environ", {"ESTOA_MP_MODE": "sandbox", "ESTOA_WEBHOOK_PREVIEW": "true",
                              "ESTOA_MP_WEBHOOK_SECRET": "sandbox-fixture-only"})
    @patch("accounts_webhook_inbox.connection")
    def test_simulator_topic_mismatch_does_not_change_signed_tuple(self, connection):
        subscription = "e7ddad4aa5054842a3878aafb5fd33ef"
        request_id = "Simulator-Fixture"
        ts = str(time.time_ns() // 1_000_000)
        manifest = f"id:{subscription};request-id:{request_id};ts:{ts};"
        digest = hmac.new(b"sandbox-fixture-only", manifest.encode(), hashlib.sha256).hexdigest()
        headers = {"x-request-id": request_id, "x-signature": f"ts={ts},v1={digest}"}
        body = {"type": "subscription_preapproval", "action": "updated", "data": {"id": subscription}}
        response = self.client.post(
            f"/payments/webhook?data.id={subscription}&type=subscription_authorized_payment",
            json=body, headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        insert = connection.return_value.__enter__.return_value.execute
        self.assertEqual(insert.call_args.args[1], (request_id, subscription))

        # The body cannot supply or replace a signed URL resource ID.
        for suffix, status in (("?type=subscription_preapproval", 400),
                               ("?data.id=7034543574&type=subscription_preapproval", 401)):
            with self.subTest(status=status):
                response = self.client.post("/payments/webhook" + suffix, json=body, headers=headers)
                self.assertEqual(response.status_code, status)
        self.assertEqual(connection.call_count, 1)
