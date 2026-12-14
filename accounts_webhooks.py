"""Signature verification only; provider contract must be verified before exposure."""
import hashlib
import hmac
import os
import re
import time
import logging

logger=logging.getLogger(__name__)
SANDBOX_RENDER_SERVICE_ID = "srv-dc7j1hmtlv9c738h5k0g"
DIAGNOSTIC_MAX_SECONDS = 1800


def diagnostic_enabled(now):
    until = os.environ.get("ESTOA_MP_WEBHOOK_DIAGNOSTIC_UNTIL", "")
    return (
        os.environ.get("RENDER_SERVICE_ID") == SANDBOX_RENDER_SERVICE_ID
        and os.environ.get("ESTOA_MP_MODE") == "sandbox"
        and os.environ.get("ESTOA_WEBHOOK_PREVIEW") == "true"
        and re.fullmatch(r"[0-9]{10}", until) is not None
        and 0 < int(until) - now <= DIAGNOSTIC_MAX_SECONDS
    )


def diagnose_input_counts(data_ids, request_ids, signatures):
    if diagnostic_enabled(time.time()):
        logger.info(
            "Sandbox webhook diagnostic: ambiguous_input data_id_count=%d request_id_count=%d signature_count=%d",
            data_ids, request_ids, signatures,
        )


def reject(reason):
    logger.warning('Webhook signature rejected: %s',reason)
    return False

def verify_signature(data_id, request_id, signature, now=None):
    now = time.time() if now is None else now
    secret=os.environ.get("ESTOA_MP_WEBHOOK_SECRET","")
    diagnostic = {}
    if diagnostic_enabled(now):
        diagnostic = {
            "secret_present": bool(secret),
            "secret_outer_whitespace": secret != secret.strip(),
            "data_id_present": bool(data_id),
            "request_id_present": bool(request_id),
            "signature_present": bool(signature),
        }

    def finish(reason):
        if diagnostic:
            logger.info("Sandbox webhook diagnostic: outcome=%s checks=%s", reason or "match", diagnostic)
        return reject(reason) if reason else True

    if not secret:
        return finish("missing webhook secret")
    if not data_id or not request_id or not signature:
        return finish("missing signed input")
    data_id_valid = re.fullmatch(r"[A-Za-z0-9_-]{1,200}", data_id) is not None
    request_id_valid = re.fullmatch(r"[A-Za-z0-9_-]{1,200}", request_id) is not None
    if diagnostic:
        diagnostic.update(data_id_format_ok=data_id_valid, request_id_format_ok=request_id_valid,
                          data_id_lowercased=data_id != data_id.lower())
    if not data_id_valid or not request_id_valid:
        return finish("invalid identifier format")
    parts={}
    for item in signature.split(","):
        key,sep,value=item.partition("=")
        key,value=key.strip(),value.strip()
        if not sep or key in parts:
            return finish("invalid signature fields")
        parts[key]=value
    ts=parts.get("ts","")
    digest=parts.get("v1","")
    ts_valid = re.fullmatch(r"(?:[0-9]{10}|[0-9]{13})", ts) is not None
    digest_valid = re.fullmatch(r"[0-9a-fA-F]{64}", digest) is not None
    if diagnostic:
        diagnostic.update(ts_present=bool(ts), v1_present=bool(digest),
                          timestamp_format_ok=ts_valid, v1_format_ok=digest_valid)
    if not ts_valid or not digest_valid:
        return finish("invalid timestamp or digest format")
    timestamp=int(ts)
    if len(ts)==13:
        timestamp/=1000
    skew = now - timestamp
    if diagnostic:
        diagnostic.update(timestamp_units="ms" if len(ts) == 13 else "s",
                          timestamp_window="old" if skew > 300 else "future" if skew < -300 else "in_window")
    if abs(skew)>300:
        return finish("timestamp outside allowed window")
    # Preserve the signed timestamp text. Convert milliseconds only for the freshness check.
    manifest=f"id:{data_id.lower()};request-id:{request_id};ts:{ts};"
    expected=hmac.new(secret.encode(),manifest.encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,digest.lower()):
        return finish("HMAC mismatch")
    return finish(None)
