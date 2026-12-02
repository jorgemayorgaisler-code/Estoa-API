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
                from accounts_payments import NoRedirect
                from urllib.request import Request, build_opener
                import json
                token=os.environ.get("ESTOA_MP_PREVIOUS_TEST_ACCESS_TOKEN","")
                print("Previous token configured:",bool(token),"valid prefix:",token.startswith("TEST-"),"trimmed prefix valid:",token.strip().startswith("TEST-"))
                if os.environ.get("ESTOA_MP_MODE")!="sandbox" or not token.startswith("TEST-"):
                    raise RuntimeError("Previous test token required")
                url="https://api.mercadopago.com/preapproval/search?"+urlencode({"external_reference":str(row["account_id"]),"limit":100})
                with build_opener(NoRedirect()).open(Request(url,headers={"Authorization":"Bearer "+token},method="GET"),timeout=15) as response:
                    raw=response.read(1048577)
                    if len(raw)>1048576: raise ValueError("Response too large")
                    previous=json.loads(raw)
                matches=[x for x in previous.get("results",[]) if str(x.get("external_reference"))==str(row["account_id"])]
                print("Previous credential matching subscriptions:",len(matches),"statuses:",[x.get("status") for x in matches])
                print("Previous credential reported total:",previous.get("paging",{}).get("total","unknown"))
    except Exception as exc:
        print("Sandbox identity check failed:",type(exc).__name__,getattr(exc,"code",""))
if __name__=="__main__":
    main()
