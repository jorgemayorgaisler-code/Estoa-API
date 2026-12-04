"""Isolated preview entrypoint: uvicorn accounts_preview:app.
Never deploy alongside public production credentials.
"""
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from accounts_store import session_account
from accounts_entitlements import allowed_stations
from app import stations
from app import app as source_app, REG
from accounts_routes import build_router
from accounts_navigation import build_navigation_router

app=FastAPI(title="ESTOA private preview")
valid=frozenset(str(x) for x in REG.station_id)
app.include_router(build_router(valid))
app.include_router(build_navigation_router(source_app,valid))

@app.get("/health")
def health():
    return {"status":"ok","service":"ESTOA private preview"}

bearer=HTTPBearer(auto_error=False)

@app.get("/private/stations")
def private_stations(auth: HTTPAuthorizationCredentials=Depends(bearer)):
    account_id=session_account(auth.credentials) if auth else None
    if account_id is None:
        raise HTTPException(401,"Authentication required")
    allowed=allowed_stations(account_id,valid)
    return [dict(s, included=s["station_id"] in allowed) for s in stations()]

import os
from urllib.parse import urlsplit
from fastapi.middleware.cors import CORSMiddleware
origin=os.environ.get("ESTOA_PREVIEW_ORIGIN","")
if origin:
    parsed=urlsplit(origin)
    if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment or "*" in origin:
        raise RuntimeError("Invalid preview origin")
    app.add_middleware(CORSMiddleware,allow_origins=[origin],allow_methods=["GET","POST"],allow_headers=["Authorization","Content-Type"],allow_credentials=False)

@app.middleware("http")
async def no_private_cache(request,call_next):
    response=await call_next(request)
    if request.url.path.startswith(("/private/","/accounts/","/admin/","/payments/")):
        response.headers["Cache-Control"]="no-store"
        response.headers["Pragma"]="no-cache"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    return response

if os.environ.get("ESTOA_EMAIL_PREVIEW")=="true":
    from accounts_email_routes import build_email_router
    app.include_router(build_email_router())

if os.environ.get("ESTOA_WEBHOOK_PREVIEW")=="true" and os.environ.get("ESTOA_MP_MODE")=="sandbox":
    from accounts_webhook_routes import build_webhook_router
    app.include_router(build_webhook_router())

@app.get("/ready")
def readiness():
    from accounts_readiness import database_ready
    if not database_ready():
        raise HTTPException(503,"Preview not ready",headers={"Cache-Control":"no-store"})
    from fastapi.responses import JSONResponse
    return JSONResponse({"status":"ready"},headers={"Cache-Control":"no-store"})


# Explicitly enabled read-only acceptance probe, restricted to the isolated sandbox.
if os.environ.get("ESTOA_SANDBOX_PAYMENT_PROBE")=="true":
    @app.on_event("startup")
    def sandbox_payment_probe():
        try:
            if os.environ.get("ESTOA_MP_MODE")!="sandbox" or not os.environ.get("ESTOA_MP_TEST_ACCESS_TOKEN","").startswith("APP_USR-"):
                raise RuntimeError("Sandbox required")
            if urlsplit(os.environ["ESTOA_DATABASE_URL"]).hostname not in ("dpg-dc7j21m7bikc73ftf160-a","dpg-dc7j21m7bikc73ftf160-a.oregon-postgres.render.com"):
                raise RuntimeError("Sandbox database required")
            from accounts_store import connection
            from accounts_payments import fetch_subscription, fetch_authorized_payment, fetch_payment
            sid="e7ddad4aa5054842a3878aafb5fd33ef"
            with connection() as conn:
                row=conn.execute("SELECT s.account_id FROM subscriptions s JOIN accounts a ON a.id=s.account_id WHERE s.provider_id=%s AND a.email=%s",(sid,os.environ["ESTOA_SANDBOX_TEST_EMAIL"].strip().lower())).fetchone()
            if not row:
                raise RuntimeError("Local subscription missing")
            s=fetch_subscription(sid)
            i=fetch_authorized_payment("7034543574")
            p=fetch_payment("192899495874")
            import json
            evidence={"subscription_status":s.get("status") if s.get("status") in ("authorized","pending","paused","cancelled") else "other",
                      "account_match":str(s.get("external_reference"))==str(row["account_id"]),
                      "invoice_subscription_match":str(i.get("preapproval_id"))==sid,
                      "invoice_payment_match":str((i.get("payment") or {}).get("id"))=="192899495874",
                      "payment_id_match":str(p.get("id"))=="192899495874",
                      "approved":p.get("status")=="approved",
                      "amount_match":p.get("transaction_amount")==990,
                      "currency_match":p.get("currency_id")=="CLP",
                      "seller_match":str(p.get("collector_id"))=="3753384627",
                      "buyer_match":str((p.get("payer") or {}).get("id"))=="3753384629",
                      "refund_zero":p.get("transaction_amount_refunded")==0,
                      "next_payment_date_present":bool(s.get("next_payment_date")),
                      "invoice_debit_date_present":bool(i.get("debit_date")),
                      "invoice_period_fields":[k for k in ("debit_date","date_created","date_last_updated","billing_period","payment") if k in i]}
            from datetime import datetime
            def safe_date(value):
                if not isinstance(value,str) or len(value)>40:
                    return None
                try:
                    dt=datetime.fromisoformat(value.replace("Z","+00:00"))
                    return dt.isoformat() if dt.tzinfo else None
                except ValueError:
                    return None
            recurring=s.get("auto_recurring") or {}
            evidence["dates"]={"next_payment":safe_date(s.get("next_payment_date")),
                               "invoice_debit":safe_date(i.get("debit_date")),
                               "payment_approved":safe_date(p.get("date_approved")),
                               "subscription_created":safe_date(s.get("date_created")),
                               "recurring_start":safe_date(recurring.get("start_date"))}
            evidence["monthly_terms_match"]=recurring.get("frequency")==1 and recurring.get("frequency_type")=="months" and recurring.get("transaction_amount")==990 and recurring.get("currency_id")=="CLP"
            print("Sandbox payment evidence:",json.dumps(evidence),flush=True)
        except Exception as exc:
            print("Sandbox payment probe failed:",type(exc).__name__,getattr(exc,"code",""),flush=True)


if os.environ.get("ESTOA_SANDBOX_RECONCILE")=="true":
    @app.on_event("startup")
    def sandbox_reconcile():
        try:
            from accounts_sandbox_reconcile import run
            run()
        except Exception as exc:
            print("Sandbox reconciliation failed:",type(exc).__name__,flush=True)
