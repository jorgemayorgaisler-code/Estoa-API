"""One-off sandbox acceptance utility. Never exposed as an HTTP endpoint."""
import os
from urllib.parse import urlparse
from accounts_store import connection

def main():
    if os.environ.get("ESTOA_MP_MODE") != "sandbox" or os.environ.get("ESTOA_SANDBOX_EXPIRE") != "true":
        raise SystemExit("Explicit sandbox expiry authorization required")
    dsn = urlparse(os.environ["ESTOA_DATABASE_URL"])
    if dsn.hostname not in ("dpg-dc7j21m7bikc73ftf160-a", "dpg-dc7j21m7bikc73ftf160-a.oregon-postgres.render.com"):
        raise SystemExit("Unexpected database host; refusing mutation")
    email = os.environ["ESTOA_SANDBOX_TEST_EMAIL"].strip().lower()
    with connection() as conn:
        row = conn.execute("""SELECT a.id FROM accounts a JOIN premium_trials t ON t.account_id=a.id
            WHERE a.email=%s AND a.email_verified_at IS NOT NULL AND a.disabled_at IS NULL
            AND t.expires_at>now() AND NOT EXISTS (SELECT 1 FROM subscriptions s WHERE s.account_id=a.id)
            FOR UPDATE OF t""", (email,)).fetchone()
        if not row:
            print("No eligible active sandbox trial; no changes")
            return
        conn.execute("""UPDATE premium_trials SET activated_at=now()-interval '1 month'-interval '1 minute',
            expires_at=now()-interval '1 minute' WHERE account_id=%s""", (row["id"],))
    print("Sandbox trial expired; activation history retained")

if __name__ == "__main__":
    main()
