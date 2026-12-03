"""One-off sandbox acceptance. No checkout, charges or webhook bypass."""
import os
from datetime import datetime
from urllib.parse import urlsplit
from accounts_store import connection
from accounts_payments import fetch_subscription, fetch_authorized_payment, fetch_payment
from accounts_payment_validation import validate_payment
from accounts_verified_periods import record_verified_period

SID="e7ddad4aa5054842a3878aafb5fd33ef"
INVOICE="7034543574"
PAYMENT="192899495874"

def date(value):
    dt=datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.utcoffset() is None:
        raise ValueError("Timezone required")
    return dt

def run():
    if os.environ.get("ESTOA_SANDBOX_RECONCILE")!="true" or os.environ.get("ESTOA_MP_MODE")!="sandbox" or not os.environ.get("ESTOA_MP_TEST_ACCESS_TOKEN","").startswith("APP_USR-"):
        raise RuntimeError("Sandbox reconciliation disabled")
    if urlsplit(os.environ["ESTOA_DATABASE_URL"]).hostname not in ("dpg-dc7j21m7bikc73ftf160-a","dpg-dc7j21m7bikc73ftf160-a.oregon-postgres.render.com"):
        raise RuntimeError("Sandbox database required")
    s,i,p=fetch_subscription(SID),fetch_authorized_payment(INVOICE),fetch_payment(PAYMENT)
    validate_payment(p,PAYMENT,990,"3753384627")
    recurring=s.get("auto_recurring") or {}
    if not (str(s.get("id"))==SID and s.get("status")=="authorized" and str(i.get("id"))==INVOICE and str(i.get("preapproval_id"))==SID and str((i.get("payment") or {}).get("id"))==PAYMENT and str((p.get("payer") or {}).get("id"))=="3753384629" and recurring.get("frequency")==1 and recurring.get("frequency_type")=="months" and recurring.get("currency_id")=="CLP" and recurring.get("transaction_amount")==990):
        raise ValueError("Provider linkage or terms mismatch")
    start,end=date(i["debit_date"]),date(s["next_payment_date"])
    # Only the observed initial invoice and next scheduled debit are accepted.
    if start!=date("2026-12-02T11:06:02-04:00") or end!=date("2027-01-02T11:06:02-04:00"):
        raise ValueError("Unexpected initial billing boundaries")
    if not start<=date(p["date_approved"])<end:
        raise ValueError("Payment outside period")
    with connection() as conn:
        row=conn.execute("""SELECT s.account_id,s.status,s.amount_clp FROM subscriptions s JOIN accounts a ON a.id=s.account_id JOIN checkout_reservations r ON r.account_id=a.id AND r.provider_id=s.provider_id AND r.status='bound' WHERE s.provider_id=%s AND a.email=%s AND a.disabled_at IS NULL AND a.email_verified_at IS NOT NULL FOR UPDATE OF s""",(SID,os.environ["ESTOA_SANDBOX_TEST_EMAIL"].strip().lower())).fetchone()
        if not row or str(row["account_id"])!=str(s.get("external_reference")) or row["amount_clp"]!=990 or row["status"] not in ("pending","authorized"):
            raise ValueError("Local linkage mismatch")
        conn.execute("UPDATE subscriptions SET status='authorized',verified_at=now() WHERE provider_id=%s",(SID,))
    expiry=record_verified_period(SID,PAYMENT,990,start,end)
    if expiry!=end:
        raise ValueError("Paid access not active")
    from accounts_entitlements import account_status
    if not account_status(row["account_id"])["paid_active"]:
        raise ValueError("Paid entitlement missing")
    print("Sandbox reconciliation verified: paid_active=true; expiry="+expiry.isoformat(),flush=True)

if __name__=="__main__":
    run()
