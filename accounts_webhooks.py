"""Signature verification only; provider contract must be verified before exposure."""
import hashlib
import hmac
import os
import re
import time
import logging

logger=logging.getLogger(__name__)
def reject(reason):
    logger.warning('Webhook signature rejected: %s',reason)
    return False

def verify_signature(data_id, request_id, signature, now=None):
    secret=os.environ.get("ESTOA_MP_WEBHOOK_SECRET","")
    if not secret:
        return reject("missing webhook secret")
    if not data_id or not request_id or not signature:
        return reject("missing signed input")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,200}",data_id) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}",request_id):
        return reject("invalid identifier format")
    parts={}
    for item in signature.split(","):
        key,sep,value=item.partition("=")
        key,value=key.strip(),value.strip()
        if not sep or key in parts:
            return reject("invalid signature fields")
        parts[key]=value
    ts=parts.get("ts","")
    digest=parts.get("v1","")
    if not re.fullmatch(r"(?:[0-9]{10}|[0-9]{13})",ts) or not re.fullmatch(r"[0-9a-fA-F]{64}",digest):
        return reject("invalid timestamp or digest format")
    timestamp=int(ts)
    if len(ts)==13:
        timestamp/=1000
    if abs((time.time() if now is None else now)-timestamp)>300:
        return reject("timestamp outside allowed window")
    # Preserve the signed timestamp text. Convert milliseconds only for the freshness check.
    manifest=f"id:{data_id.lower()};request-id:{request_id};ts:{ts};"
    expected=hmac.new(secret.encode(),manifest.encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,digest.lower()):
        return reject('HMAC mismatch')
    return True
