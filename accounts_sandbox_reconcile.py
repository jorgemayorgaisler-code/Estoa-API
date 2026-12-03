"""Reconcile sandbox invoices using authoritative GETs."""
import os
import re
from datetime import datetime
from urllib.parse import urlsplit

from accounts_payments import (
    LAUNCH_PRICE_CLP, SANDBOX_SELLER, fetch_authorized_payment, fetch_payment,
    fetch_subscription,
)
from accounts_payment_validation import validate_payment_identity
from accounts_store import connection
from accounts_verified_periods import (
    record_verified_period, refresh_locked_access, revoke_verified_payment,
)

SID = "e7ddad4aa5054842a3878aafb5fd33ef"
INVOICE = "7034543574"
PAYMENT = "192899495874"
START = datetime.fromisoformat("2026-12-02T11:06:02-04:00")
END = datetime.fromisoformat("2027-01-02T11:06:02-04:00")


def provider_date(value):
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError("Missing provider date")
    date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if date.utcoffset() is None:
        raise ValueError("Timezone required")
    return date


def require_sandbox():
    if (os.environ.get("ESTOA_SANDBOX_RECONCILE") != "true"
            or os.environ.get("ESTOA_MP_MODE") != "sandbox"
            or not os.environ.get("ESTOA_MP_TEST_ACCESS_TOKEN", "").startswith("APP_USR-")):
        raise RuntimeError("Sandbox reconciliation disabled")
    host = urlsplit(os.environ["ESTOA_DATABASE_URL"]).hostname
    if host not in ("dpg-dc7j21m7bikc73ftf160-a", "dpg-dc7j21m7bikc73ftf160-a.oregon-postgres.render.com"):
        raise RuntimeError("Sandbox database required")


def reconcile(email, invoice_id=None):
    """Apply invoice, subscription and entitlement changes in one transaction."""
    invoice_id = INVOICE if invoice_id is None else invoice_id
    if not re.fullmatch(r"[0-9]{1,40}", invoice_id):
        raise ValueError("Invalid invoice identifier")
    invoice = fetch_authorized_payment(invoice_id)
    sid = str(invoice.get("preapproval_id") or "")
    payment_id = str((invoice.get("payment") or {}).get("id") or "")
    if (str(invoice.get("id")) != invoice_id or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", sid)
            or not re.fullmatch(r"[0-9]{1,40}", payment_id)):
        raise ValueError("Invalid invoice linkage")

    with connection() as conn:
        # Use the same lock order as the payment ledger and serialize provider reads.
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 78123902))", (payment_id,))
        local = conn.execute("""
            SELECT s.account_id,s.amount_clp FROM subscriptions s
            JOIN accounts a ON a.id=s.account_id
            JOIN checkout_reservations r ON r.account_id=a.id AND r.provider_id=s.provider_id AND r.status='bound'
            WHERE s.provider_id=%s AND a.email=%s AND a.disabled_at IS NULL AND a.email_verified_at IS NOT NULL
            FOR UPDATE OF s
        """, (sid, email)).fetchone()
        if not local or local["amount_clp"] != LAUNCH_PRICE_CLP:
            raise ValueError("Local subscription mismatch")

        sub = fetch_subscription(sid)
        payment = fetch_payment(payment_id)
        refunded = validate_payment_identity(payment, payment_id, LAUNCH_PRICE_CLP, SANDBOX_SELLER)
        if (str(sub.get("id")) != sid or str(sub.get("external_reference")) != str(local["account_id"])
                or str((payment.get("payer") or {}).get("id")) != "3753384629"):
            raise ValueError("Provider linkage mismatch")
        recurring = sub.get("auto_recurring") or {}
        if (type(recurring.get("frequency")) is not int or recurring["frequency"] != 1
                or recurring.get("frequency_type") != "months" or recurring.get("currency_id") != "CLP"
                or recurring.get("transaction_amount") != LAUNCH_PRICE_CLP):
            raise ValueError("Provider terms mismatch")
        sub_status = sub.get("status")
        if sub_status == "canceled":
            sub_status = "cancelled"
        if sub_status not in ("authorized", "pending", "paused", "cancelled", "expired"):
            raise ValueError("Unknown subscription status")
        pay_status = payment.get("status")
        if pay_status not in ("approved", "pending", "in_process", "rejected", "cancelled", "refunded", "charged_back"):
            raise ValueError("Unknown payment status")
        if refunded and pay_status != "charged_back":
            pay_status = "refunded"
        approved_at = provider_date(payment.get("date_approved")) if pay_status == "approved" else None
        debit = provider_date(invoice.get("debit_date"))
        initial = (sid, invoice_id, payment_id) == (SID, INVOICE, PAYMENT)
        if initial and debit != START:
            raise ValueError("Unconfirmed invoice date")

        stored = conn.execute("""
            INSERT INTO subscription_invoices(provider_invoice_id,provider_id,provider_payment_id,debit_at,payment_status)
            VALUES (%s,%s,%s,%s,%s)
            ON CONFLICT (provider_invoice_id) DO UPDATE SET
              verified_at=now(),
              payment_status=CASE
                WHEN subscription_invoices.payment_status='charged_back' THEN 'charged_back'
                WHEN subscription_invoices.payment_status='refunded' AND EXCLUDED.payment_status<>'charged_back' THEN 'refunded'
                ELSE EXCLUDED.payment_status END
            WHERE subscription_invoices.provider_id=EXCLUDED.provider_id
              AND subscription_invoices.provider_payment_id=EXCLUDED.provider_payment_id
              AND subscription_invoices.debit_at=EXCLUDED.debit_at
            RETURNING payment_status
        """, (invoice_id, sid, payment_id, debit, pay_status)).fetchone()
        if not stored:
            raise ValueError("Conflicting invoice identity")
        pay_status = stored["payment_status"]
        status = conn.execute("""
            UPDATE subscriptions SET status=CASE WHEN status IN ('cancelled','expired') THEN status ELSE %s END,
            verified_at=now() WHERE provider_id=%s RETURNING status
        """, (sub_status, sid)).fetchone()["status"]
        if pay_status in ("refunded", "charged_back"):
            return revoke_verified_payment(sid, payment_id, pay_status, conn=conn)
        if initial and status == "authorized" and pay_status == "approved":
            # Only this initial invoice has an observed, reviewed pair of boundaries.
            if provider_date(sub.get("next_payment_date")) != END or not START <= approved_at < END:
                raise ValueError("Unconfirmed paid period")
            return record_verified_period(sid, payment_id, LAUNCH_PRICE_CLP, START, END, conn=conn)
        if pay_status != "approved":
            # An authoritative non-approved response cannot continue to unlock this period.
            conn.execute("""
                UPDATE subscription_payments SET status='unconfirmed',verified_at=now()
                WHERE provider_id=%s AND provider_payment_id=%s AND status='approved'
            """, (sid, payment_id))
        return refresh_locked_access(conn, sid)


def run(invoice_id=None):
    require_sandbox()
    expiry = reconcile(os.environ["ESTOA_SANDBOX_TEST_EMAIL"].strip().lower(), invoice_id)
    print("Sandbox reconciliation committed; current paid period:", bool(expiry), flush=True)


def process_notification(invoice_id=None):
    """Process a signed inbox delivery for the selected sandbox invoice."""
    from accounts_webhook_worker import claim, finish

    require_sandbox()
    email = os.environ["ESTOA_SANDBOX_TEST_EMAIL"].strip().lower()
    invoice_id = INVOICE if invoice_id is None else invoice_id
    item = claim(resource_id=invoice_id)
    if not item:
        return
    try:
        reconcile(email, invoice_id)
    except Exception:
        finish(item["request_id"], item["lease_token"], False)
        raise
    finish(item["request_id"], item["lease_token"], True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notification", action="store_true")
    parser.add_argument("--invoice-id")
    args = parser.parse_args()
    if args.notification:
        process_notification(args.invoice_id)
    else:
        run(args.invoice_id)
