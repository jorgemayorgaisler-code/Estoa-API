import os
import uuid
import unittest
from accounts_store import register, connection
from accounts_checkout import reserve_checkout
from accounts_entitlements import activate_trial

@unittest.skipUnless(os.getenv("ESTOA_TEST_DATABASE")=="1","Requires isolated database")
class CheckoutTests(unittest.TestCase):
    def test_checkout_requires_completed_trial_and_expiry_creates_nothing(self):
        aid = register(f"{uuid.uuid4()}@example.test", "test-password-long")
        try:
            with connection() as conn:
                conn.execute("UPDATE accounts SET email_verified_at=now() WHERE id=%s", (aid,))
            with self.assertRaises(PermissionError):
                reserve_checkout(aid)
            activate_trial(aid)
            with self.assertRaises(PermissionError):
                reserve_checkout(aid)
            with connection() as conn:
                self.assertIsNone(conn.execute(
                    "SELECT 1 FROM checkout_reservations WHERE account_id=%s", (aid,)).fetchone())
                conn.execute("""UPDATE premium_trials SET activated_at=now()-interval '2 months',
                    expires_at=now()-interval '1 month' WHERE account_id=%s""", (aid,))
                self.assertIsNone(conn.execute(
                    "SELECT 1 FROM subscriptions WHERE account_id=%s", (aid,)).fetchone())
            reserve_checkout(aid)
        finally:
            with connection() as conn:
                conn.execute("DELETE FROM checkout_reservations WHERE account_id=%s", (aid,))
                conn.execute("DELETE FROM accounts WHERE id=%s", (aid,))

    def test_duplicate(self):
        aid=register(f"{uuid.uuid4()}@example.test","test-password-long")
        try:
            with connection() as conn:
                conn.execute("UPDATE accounts SET email_verified_at=now() WHERE id=%s",(aid,))
                conn.execute("""INSERT INTO premium_trials(account_id,activated_at,expires_at)
                    VALUES (%s,now()-interval '2 months',now()-interval '1 month')""", (aid,))
            reserve_checkout(aid)
            with self.assertRaises(PermissionError):
                reserve_checkout(aid)
        finally:
            with connection() as conn:
                conn.execute("DELETE FROM checkout_reservations WHERE account_id=%s",(aid,))
                conn.execute("DELETE FROM accounts WHERE id=%s",(aid,))
