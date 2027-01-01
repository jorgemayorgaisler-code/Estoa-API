"""Internal Mercado Pago client. Not exposed or enabled in production."""
import json
import math
import os
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit

LAUNCH_PRICE_CLP = 990
BASE = "https://api.mercadopago.com"
SANDBOX_SELLER = "3753384627"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url,code,"Provider redirect rejected",headers,fp)


def _reject_json_constant(value):
    raise ValueError("Invalid provider JSON constant")


def _finite_json_float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Invalid provider JSON number")
    return result


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate provider JSON key")
        result[key] = value
    return result


def read_provider_json(opener, request):
    try:
        with opener.open(request, timeout=15) as response:
            raw = response.read(1048577)
    except HTTPError as exc:
        exc.close()
        raise HTTPError(BASE, exc.code, "Provider request failed", None, None) from None
    if len(raw) > 1048576:
        raise ValueError("Provider response too large")
    try:
        result = json.loads(raw, parse_constant=_reject_json_constant, parse_float=_finite_json_float, object_pairs_hook=_unique_json_object)
    except (ValueError, UnicodeError, RecursionError):
        raise ValueError("Invalid provider response") from None
    if not isinstance(result, dict):
        raise ValueError("Invalid provider response")
    # Enforce a deterministic depth limit independent of Python's decoder.
    pending = [(result, 1)]
    while pending:
        node, depth = pending.pop()
        if isinstance(node, (dict, list)):
            if depth > 64:
                raise ValueError("Invalid provider response")
            children = node.values() if isinstance(node, dict) else node
            pending.extend((child, depth + 1) for child in children
                           if isinstance(child, (dict, list)))
    return result


def provider_request(path, payload=None):
    parsed = urlsplit(path)
    allowed = re.fullmatch(r"/(?:users/me|preapproval(?:/[A-Za-z0-9_-]+)?|authorized_payments/[0-9]+|v1/payments/[0-9]+)", parsed.path)
    search = parsed.path == "/preapproval/search" and payload is None
    if path != parsed.geturl() or parsed.scheme or parsed.netloc or parsed.fragment or not (allowed or search) or (parsed.query and not search):
        raise ValueError("Invalid provider endpoint")
    if payload is not None and path != "/preapproval":
        raise ValueError("Invalid provider method")

    token=os.environ.get("ESTOA_MP_TEST_ACCESS_TOKEN","")
    if os.environ.get("ESTOA_MP_MODE")!="sandbox" or not token.startswith(("TEST-","APP_USR-")):
        raise RuntimeError("Sandbox credentials required")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    if token.startswith("APP_USR-"):
        identity=Request(BASE+"/users/me", headers={"Authorization":"Bearer "+token})
        try:
            user = read_provider_json(opener, identity)
        except ValueError:
            raise RuntimeError("Invalid sandbox seller response") from None
        tags=user.get("tags")
        if str(user.get("id"))!=SANDBOX_SELLER or not isinstance(tags,list) or "test_user" not in tags:
            raise RuntimeError("Verified sandbox seller required")
    req=Request(BASE+path, data=json.dumps(payload).encode() if payload is not None else None,
                headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},
                method="POST" if payload is not None else "GET")
    return read_provider_json(opener, req)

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
