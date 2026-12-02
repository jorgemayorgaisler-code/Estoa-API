"""Read-only diagnostic for sandbox credentials; never logs secrets."""
from accounts_payments import provider_request

def main():
    try:
        user=provider_request("/users/me")
        if str(user.get("id"))!="3753384627" or "test_user" not in user.get("tags",[]):
            raise RuntimeError("Unexpected seller")
        print("Sandbox seller identity verified")
        from accounts_store import connection
        from urllib.parse import urlparse, urlencode
        import os
        if urlparse(os.environ["ESTOA_DATABASE_URL"]).hostname not in ("dpg-dc7j21m7bikc73ftf160-a","dpg-dc7j21m7bikc73ftf160-a.oregon-postgres.render.com"):
            raise RuntimeError("Unexpected database")
        with connection() as conn:
            rows=conn.execute("""SELECT r.account_id,r.status,r.provider_id FROM checkout_reservations r
                JOIN accounts a ON a.id=r.account_id WHERE a.email=%s""",
                (os.environ["ESTOA_SANDBOX_TEST_EMAIL"].strip().lower(),)).fetchall()
            for row in rows:
                print("Local reservation status:",row["status"],"provider linked:",bool(row["provider_id"]))
                result=provider_request("/preapproval/search?"+urlencode({"external_reference":str(row["account_id"]),"limit":100}))
                matches=[x for x in result.get("results",[]) if str(x.get("external_reference"))==str(row["account_id"])]
                print("Current seller matching subscriptions:",len(matches),"statuses:",[x.get("status") for x in matches])
                print("Provider reported total:",result.get("paging",{}).get("total","unknown"))
    except Exception as exc:
        print("Sandbox identity check failed:",type(exc).__name__,getattr(exc,"code",""))
if __name__=="__main__":
    main()
