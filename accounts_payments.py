"""Internal Mercado Pago client. Not exposed or enabled in production."""
import json
import os
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.parse import quote

LAUNCH_PRICE_CLP = 990
BASE = "https://api.mercadopago.com"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url,code,"Provider redirect rejected",headers,fp)

def provider_request(path, payload=None):
    token=os.environ.get("ESTOA_MP_TEST_ACCESS_TOKEN","")
    if os.environ.get("ESTOA_MP_MODE")!="sandbox" or not token.startswith(("TEST-","APP_USR-")):
        raise RuntimeError("Sandbox credentials required")
    if token.startswith("APP_USR-"):
        identity=Request(BASE+"/users/me", headers={"Authorization":"Bearer "+token})
        with build_opener(NoRedirect()).open(identity,timeout=15) as response:
            raw=response.read(1048577)
        if len(raw)>1048576:
            raise RuntimeError("Invalid sandbox seller response")
        try:
            user=json.loads(raw)
        except (ValueError, UnicodeError) as exc:
            raise RuntimeError("Invalid sandbox seller response") from exc
        if not isinstance(user,dict):
            raise RuntimeError("Invalid sandbox seller response")
        tags=user.get("tags")
        if str(user.get("id"))!="3753384627" or not isinstance(tags,list) or "test_user" not in tags:
            raise RuntimeError("Verified sandbox seller required")
    req=Request(BASE+path, data=json.dumps(payload).encode() if payload is not None else None,
                headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},
                method="POST" if payload is not None else "GET")
    try:
        response=build_opener(NoRedirect()).open(req,timeout=15)
    except HTTPError as exc:
        # Log only recognized validation categories, never raw provider data.
        try:
            error=json.loads(exc.read(16384))
            message=str(error.get("message","")).lower()
            categories=[word for word in ("payer_email","payer","collector","transaction_amount","minimum","maximum","currency","back_url","auto_recurring","frequency","test","card","status","application","preapproval","invalid","required","country") if word in message]
            print("Mercado Pago validation:",exc.code,"categories:",categories,flush=True)
            import re
            def safe(value):
                value=str(value)[:1000]
                value=re.sub(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+", "[email]", value)
                value=re.sub(r"(?:APP_USR|TEST)-[^\s,;]+", "[credential]", value, flags=re.I)
                value=re.sub(r"\b\d{6,}\b", "[id]", value)
                value=re.sub(r"https?://[^\s]+", "[url]", value)
                return value
            causes=error.get("cause",[])
            if not isinstance(causes,list): causes=[causes]
            print("Mercado Pago support diagnostic:",json.dumps({"message":safe(error.get("message","")),"error":safe(error.get("error","")),"cause":[{k:safe(c[k]) for k in ("code","description","message") if k in c} if isinstance(c,dict) else safe(c) for c in causes[:5]]}),flush=True)
        except Exception:
            print("Mercado Pago validation:",exc.code,"unclassified",flush=True)
        raise
    with response:
        raw=response.read(1048577)
        if len(raw)>1048576:
            raise ValueError("Provider response too large")
        result=json.loads(raw)
        if not isinstance(result,dict):
            raise ValueError("Invalid provider response")
        return result

def create_pending_subscription(account_id, verified_email):
    """Caller must verify eligibility, consent and prevent duplicate creation."""
    back_url=os.environ.get("ESTOA_MP_BACK_URL","")
    parsed=urlsplit(back_url)
    if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise RuntimeError("HTTPS return URL required")
    buyer=os.environ.get("ESTOA_SANDBOX_BUYER_EMAIL","")
    if buyer:
        if os.environ.get("ESTOA_MP_MODE")!="sandbox" or not buyer.endswith("@testuser.com") or not os.environ.get("ESTOA_MP_TEST_ACCESS_TOKEN","").startswith("APP_USR-"):
            raise RuntimeError("Sandbox buyer override rejected")
        verified_email=buyer
    return provider_request("/preapproval", {
        "reason":"ESTOA Premium",
        "external_reference":str(account_id),
        "payer_email":verified_email,
        "auto_recurring":{"frequency":1,"frequency_type":"months","transaction_amount":LAUNCH_PRICE_CLP,"currency_id":"CLP"},
        "back_url":back_url,
        "status":"pending"
    })

def fetch_subscription(provider_id):
    return provider_request("/preapproval/"+quote(provider_id,safe=""))

def fetch_authorized_payment(resource_id):
    return provider_request("/authorized_payments/"+quote(str(resource_id),safe=""))

def fetch_payment(resource_id):
    return provider_request("/v1/payments/"+quote(str(resource_id),safe=""))
