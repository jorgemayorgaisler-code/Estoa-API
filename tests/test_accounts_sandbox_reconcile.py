import hashlib
import hmac
import os
import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import accounts_sandbox_reconcile as sandbox
from accounts_entitlements import account_status
from accounts_store import connection
from accounts_webhook_inbox import receive_notification


@unittest.skipUnless(os.environ.get("ESTOA_TEST_DATABASE") == "1", "requires disposable PostgreSQL")
class SandboxReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.account = uuid.uuid4()
        self.email = f"{self.account}@example.test"
        self.sid = uuid.uuid4().hex
        self.invoice_id = str(uuid.uuid4().int)
        self.payment_id = str(uuid.uuid4().int)
        self.start = datetime.now(timezone.utc) - timedelta(days=1)
        self.end = self.start + timedelta(days=31)
        self.enterContext(patch.multiple(sandbox, SID=self.sid, INVOICE=self.invoice_id,
                                        PAYMENT=self.payment_id, START=self.start, END=self.end))
        self.sub = {"id": self.sid, "status": "authorized", "external_reference": str(self.account),
                    "next_payment_date": self.end.isoformat(), "auto_recurring": {
                        "currency_id": "CLP", "transaction_amount": 990,
                        "frequency": 1, "frequency_type": "months"}}
        self.invoice = {"id": self.invoice_id, "preapproval_id": self.sid,
                        "debit_date": self.start.isoformat(), "payment": {"id": self.payment_id}}
        self.payment = {"id": self.payment_id, "collector_id": sandbox.SANDBOX_SELLER,
                        "payer": {"id": "3753384629"}, "currency_id": "CLP", "transaction_amount": 990,
                        "transaction_amount_refunded": 0, "status": "approved",
                        "date_approved": self.start.isoformat()}
        for name, record in (("subscription", self.sub), ("authorized_payment", self.invoice), ("payment", self.payment)):
            self.enterContext(patch.object(sandbox, "fetch_" + name, return_value=record))
        with connection() as conn:
            conn.execute("INSERT INTO accounts(id,email,password_hash,email_verified_at) VALUES (%s,%s,'test',now())",
                         (self.account, self.email))
            conn.execute("INSERT INTO subscriptions(provider_id,account_id,status,amount_clp) VALUES (%s,%s,'pending',990)",
                         (self.sid, self.account))
            conn.execute("INSERT INTO checkout_reservations(account_id,request_id,provider_id,status) VALUES (%s,%s,%s,'bound')",
                         (self.account, uuid.uuid4(), self.sid))
        self.addCleanup(self.delete_fixture)

    def delete_fixture(self):
        with connection() as conn:
            conn.execute("DELETE FROM payment_webhook_inbox WHERE resource_id=%s", (self.invoice_id,))
            for table in ("subscription_invoices", "payment_revocations", "subscription_payments", "checkout_reservations", "subscriptions"):
                conn.execute(f"DELETE FROM {table} WHERE provider_id=%s", (self.sid,))
            conn.execute("DELETE FROM accounts WHERE id=%s", (self.account,))

    def test_duplicate_signed_deliveries_and_refund(self):
        self.enterContext(patch.dict(os.environ, {"ESTOA_MP_WEBHOOK_SECRET": "fixture-only",
                                                 "ESTOA_SANDBOX_TEST_EMAIL": self.email}))
        self.enterContext(patch.object(sandbox, "require_sandbox"))
        for request in ("invoice-" + uuid.uuid4().hex for _ in range(2)):
            stamp = str(int(time.time()))
            message = f"id:{self.invoice_id};request-id:{request};ts:{stamp};"
            digest = hmac.new(b"fixture-only", message.encode(), hashlib.sha256).hexdigest()
            signature = f"ts={stamp},v1={digest}"
            self.assertEqual(receive_notification(self.invoice_id, request, signature), "accepted")
            self.assertEqual(receive_notification(self.invoice_id, request, signature), "duplicate")
            sandbox.process_notification()
        self.assertTrue(account_status(self.account)["paid_active"])
        with connection() as conn:
            self.assertEqual(conn.execute("SELECT count(*) AS n FROM subscription_payments WHERE provider_id=%s",
                                          (self.sid,)).fetchone()["n"], 1)
            self.assertEqual(conn.execute("SELECT count(*) AS n FROM payment_webhook_inbox WHERE resource_id=%s AND state='processed'",
                                          (self.invoice_id,)).fetchone()["n"], 2)
        self.payment["transaction_amount_refunded"] = 1
        self.assertIsNone(sandbox.reconcile(self.email))
        self.payment["transaction_amount_refunded"] = 0
        self.assertIsNone(sandbox.reconcile(self.email))
        self.assertFalse(account_status(self.account)["paid_active"])

    def test_rejection_and_cancellation(self):
        self.payment["status"] = "rejected"
        self.assertIsNone(sandbox.reconcile(self.email))
        with connection() as conn:
            status = conn.execute("SELECT payment_status FROM subscription_invoices WHERE provider_id=%s",
                                  (self.sid,)).fetchone()
        self.assertEqual(status["payment_status"], "rejected")
        self.payment["status"] = "approved"
        self.assertEqual(sandbox.reconcile(self.email), self.end)
        self.sub["status"] = "canceled"
        del self.sub["next_payment_date"]
        self.assertIsNone(sandbox.reconcile(self.email))
        self.assertFalse(account_status(self.account)["paid_active"])

    def test_invalid_identity_terms_and_period_leave_no_writes(self):
        for record, field, invalid in (
            (self.sub, "external_reference", str(uuid.uuid4())),
            (self.invoice, "payment", {"id": "different"}),
            (self.payment, "transaction_amount", 991),
            (self.payment, "currency_id", "USD"),
            (self.sub, "next_payment_date", self.start.isoformat()),
        ):
            with self.subTest(field=field):
                original = record[field]
                record[field] = invalid
                with self.assertRaises(ValueError):
                    sandbox.reconcile(self.email)
                record[field] = original
        with connection() as conn:
            self.assertIsNone(conn.execute("SELECT 1 FROM subscription_invoices WHERE provider_id=%s", (self.sid,)).fetchone())
            row = conn.execute("SELECT status,access_until FROM subscriptions WHERE provider_id=%s", (self.sid,)).fetchone()
            self.assertEqual((row["status"], row["access_until"]), ("pending", None))

    def test_approved_invoice_without_confirmed_boundaries_is_stored_without_access(self):
        later_invoice = "42" + self.invoice_id[:30]
        self.invoice["id"] = later_invoice
        del self.sub["next_payment_date"]
        self.assertIsNone(sandbox.reconcile(self.email, later_invoice))
        self.assertFalse(account_status(self.account)["paid_active"])
        with connection() as conn:
            row = conn.execute("SELECT payment_status FROM subscription_invoices WHERE provider_invoice_id=%s",
                               (later_invoice,)).fetchone()
            self.assertEqual(row["payment_status"], "approved")
            self.assertIsNone(conn.execute("SELECT 1 FROM subscription_payments WHERE provider_id=%s", (self.sid,)).fetchone())

    def test_expired_confirmed_period_persists_without_granting_access(self):
        start = self.start - timedelta(days=35)
        end = start + timedelta(days=31)
        self.invoice["debit_date"] = self.payment["date_approved"] = start.isoformat()
        self.sub["next_payment_date"] = end.isoformat()
        with patch.multiple(sandbox, START=start, END=end):
            self.assertIsNone(sandbox.reconcile(self.email))
        self.assertFalse(account_status(self.account)["paid_active"])
        with connection() as conn:
            row = conn.execute("SELECT period_end FROM subscription_payments WHERE provider_payment_id=%s",
                               (self.payment_id,)).fetchone()
            self.assertEqual(row["period_end"], end)
