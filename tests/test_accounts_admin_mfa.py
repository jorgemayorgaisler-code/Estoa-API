import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import unittest
import uuid

import cbor2
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.hashes import SHA256
from fastapi import FastAPI
from fastapi.testclient import TestClient

from accounts_admin_mfa import AdminMFA, revoke_credential
from accounts_admin_routes import build_admin_router
from accounts_security import new_session
from accounts_store import connection, logout

ORIGIN = "https://admin.example.test"
RP_HASH = hashlib.sha256(b"admin.example.test").digest()


def encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


class Authenticator:
    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.id = uuid.uuid4().bytes

    def response(self, kind, options, origin=ORIGIN, count=1, uv=True):
        client = json.dumps({
            "type": f"webauthn.{kind}", "challenge": options["challenge"], "origin": origin,
        }).encode()
        result = {"clientDataJSON": encode(client)}
        flags = 1 | (4 if uv else 0)
        if kind == "create":
            point = self.key.public_key().public_numbers()
            cose = cbor2.dumps({1: 2, 3: -7, -1: 1,
                                -2: point.x.to_bytes(32, "big"), -3: point.y.to_bytes(32, "big")})
            auth_data = RP_HASH + bytes([flags | 64]) + bytes(20) + len(self.id).to_bytes(2, "big") + self.id + cose
            result["attestationObject"] = encode(cbor2.dumps({
                "fmt": "none", "authData": auth_data, "attStmt": {},
            }))
        else:
            auth_data = RP_HASH + bytes([flags]) + count.to_bytes(4, "big")
            result["authenticatorData"] = encode(auth_data)
            result["signature"] = encode(self.key.sign(
                auth_data + hashlib.sha256(client).digest(), ec.ECDSA(SHA256())))
        return {"id": encode(self.id), "rawId": encode(self.id), "type": "public-key", "response": result}


class AdminMFAConfigurationTests(unittest.TestCase):
    def test_origin_must_be_canonical_https(self):
        for origin in ("http://admin.example.test", ORIGIN + "/", ORIGIN + ":8443",
                       "https://name@admin.example.test", ORIGIN + "?x=1"):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                AdminMFA(origin)


@unittest.skipUnless(os.environ.get("ESTOA_TEST_DATABASE") == "1", "requires disposable PostgreSQL")
class AdminMFAIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.account_id = uuid.uuid4()
        self.addCleanup(self.delete_account)
        self.token, self.digest, expires = new_session()
        self.other, self.other_digest, other_expires = new_session()
        with connection() as conn:
            conn.execute("""INSERT INTO accounts(id,email,password_hash,email_verified_at)
                VALUES (%s,%s,'test',now())""", (self.account_id, f"{self.account_id}@example.test"))
            conn.execute("INSERT INTO account_admin_grants(account_id) VALUES (%s)", (self.account_id,))
            for digest, expiry in [(self.digest, expires), (self.other_digest, other_expires)]:
                conn.execute("INSERT INTO account_sessions(token_hash,account_id,expires_at) VALUES (%s,%s,%s)",
                             (digest, self.account_id, expiry))
        self.mfa = AdminMFA(ORIGIN)
        self.authenticator = Authenticator()
        app = FastAPI()
        app.include_router(build_admin_router(ORIGIN))
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def delete_account(self):
        with connection() as conn:
            conn.execute("DELETE FROM admin_access_audit WHERE account_id=%s", (self.account_id,))
            conn.execute("DELETE FROM accounts WHERE id=%s", (self.account_id,))

    def enroll(self):
        with self.assertRaises(PermissionError):
            self.mfa.begin(self.token, "enroll")
        with connection() as conn:
            conn.execute("INSERT INTO admin_mfa_enrollment VALUES (%s,%s,now()+interval '10 minutes')",
                         (self.account_id, self.digest))
        with self.assertRaises(PermissionError):
            self.mfa.begin(self.other, "enroll")
        options = self.mfa.begin(self.token, "enroll")
        response = self.authenticator.response("create", options)
        self.assertTrue(self.mfa.finish(self.token, "enroll", response))
        self.assertFalse(self.mfa.finish(self.token, "enroll", response))

    def summary(self, token):
        return self.client.get("/admin/summary", headers={"Authorization": f"Bearer {token}"}).status_code

    def test_real_webauthn_challenge_replay_and_grant_revocation(self):
        self.assertEqual(self.summary(self.token), 403)
        self.enroll()
        self.assertEqual(self.summary(self.token), 403)
        options = self.mfa.begin(self.token, "verify")
        response = self.authenticator.response("get", options)
        self.assertFalse(self.mfa.finish(self.other, "verify", response))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.mfa.finish(self.token, "verify", response), range(2)))
        self.assertCountEqual(results, [True, False])
        self.assertEqual(self.summary(self.token), 200)
        self.assertEqual(self.summary(self.other), 403)
        with connection() as conn:
            conn.execute("UPDATE account_admin_grants SET revoked_at=now() WHERE account_id=%s", (self.account_id,))
            conn.execute("UPDATE account_admin_grants SET revoked_at=NULL WHERE account_id=%s", (self.account_id,))
        self.assertEqual(self.summary(self.token), 403)
        with self.assertRaises(PermissionError):
            self.mfa.begin(self.token, "verify")

    def test_invalid_assertions_consume_challenge_and_credential_revocation_clears_step_up(self):
        self.enroll()
        for bad in [{"origin": "https://other.example.test"}, {"uv": False}]:
            options = self.mfa.begin(self.token, "verify")
            self.assertFalse(self.mfa.finish(self.token, "verify", self.authenticator.response("get", options, **bad)))
            self.assertFalse(self.mfa.finish(self.token, "verify", self.authenticator.response("get", options)))
        options = self.mfa.begin(self.token, "verify")
        with connection() as conn:
            conn.execute("UPDATE admin_mfa_challenges SET expires_at=now() WHERE account_id=%s", (self.account_id,))
        self.assertFalse(self.mfa.finish(self.token, "verify", self.authenticator.response("get", options)))
        options = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", options)))
        options = self.mfa.begin(self.token, "verify")
        self.assertFalse(self.mfa.finish(self.token, "verify", self.authenticator.response("get", options)))
        revoke_credential(self.account_id)
        self.assertEqual(self.summary(self.token), 403)

    def test_session_revocation_clears_access(self):
        self.enroll()
        options = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", options)))
        logout(self.token)
        self.assertEqual(self.summary(self.token), 401)

    def test_operator_recovery_requires_fresh_enrollment_and_step_up(self):
        self.enroll()
        previous = self.authenticator
        revoke_credential(self.account_id)
        with self.assertRaises(PermissionError):
            self.mfa.begin(self.token, "verify")
        self.authenticator = Authenticator()
        self.enroll()
        self.assertEqual(self.summary(self.token), 403)
        options = self.mfa.begin(self.token, "verify")
        self.assertFalse(self.mfa.finish(self.token, "verify", previous.response("get", options)))
        options = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", options)))
        self.assertEqual(self.summary(self.token), 200)

    def test_expired_step_up_requires_new_assertion(self):
        self.enroll()
        options = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", options)))
        self.assertEqual(self.summary(self.token), 200)
        with connection() as conn:
            conn.execute("UPDATE admin_mfa_sessions SET expires_at=now()-interval '1 second' WHERE token_hash=%s",
                         (self.digest,))
        self.assertEqual(self.summary(self.token), 403)
        options = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", options, count=2)))
        self.assertEqual(self.summary(self.token), 200)
        self.assertEqual(self.summary(self.other), 403)


    def test_replaced_challenge_cannot_authenticate(self):
        self.enroll()
        previous = self.mfa.begin(self.token, "verify")
        current = self.mfa.begin(self.token, "verify")
        self.assertNotEqual(previous["challenge"], current["challenge"])
        self.assertFalse(self.mfa.finish(self.token, "verify", self.authenticator.response("get", previous)))
        self.assertEqual(self.summary(self.token), 403)
        self.assertFalse(self.mfa.finish(self.token, "verify", self.authenticator.response("get", current)))
        fresh = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", fresh)))
        self.assertEqual(self.summary(self.token), 200)

    def test_wrong_private_key_cannot_elevate_session(self):
        self.enroll()
        impostor = Authenticator()
        impostor.id = self.authenticator.id
        options = self.mfa.begin(self.token, "verify")
        self.assertFalse(self.mfa.finish(self.token, "verify", impostor.response("get", options)))
        self.assertEqual(self.summary(self.token), 403)
        self.assertFalse(self.mfa.finish(self.token, "verify", self.authenticator.response("get", options)))
        fresh = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", fresh)))
        self.assertEqual(self.summary(self.token), 200)

    def test_revocation_between_challenge_and_assertion_denies_access(self):
        self.enroll()
        options = self.mfa.begin(self.token, "verify")
        response = self.authenticator.response("get", options)
        revoke_credential(self.account_id)
        self.assertFalse(self.mfa.finish(self.token, "verify", response))
        self.assertEqual(self.summary(self.token), 403)
        self.assertEqual(self.summary(self.other), 403)
        with self.assertRaises(PermissionError):
            self.mfa.begin(self.token, "verify")

    def test_logout_between_challenge_and_assertion_denies_access(self):
        self.enroll()
        options = self.mfa.begin(self.token, "verify")
        response = self.authenticator.response("get", options)
        logout(self.token)
        with self.assertRaises(PermissionError):
            self.mfa.finish(self.token, "verify", response)
        self.assertEqual(self.summary(self.token), 401)
        self.assertEqual(self.summary(self.other), 403)

    def test_expired_session_between_challenge_and_assertion_denies_access(self):
        self.enroll()
        options = self.mfa.begin(self.token, "verify")
        response = self.authenticator.response("get", options)
        with connection() as conn:
            conn.execute("UPDATE account_sessions SET created_at=now()-interval '1 day', expires_at=now()-interval '1 second' WHERE token_hash=%s",
                         (self.digest,))
        with self.assertRaises(PermissionError):
            self.mfa.finish(self.token, "verify", response)
        self.assertEqual(self.summary(self.token), 401)
        self.assertEqual(self.summary(self.other), 403)

    def test_expired_enrollment_authorization_rejects_signed_registration(self):
        with connection() as conn:
            conn.execute("INSERT INTO admin_mfa_enrollment VALUES (%s,%s,now()+interval '10 minutes')",
                         (self.account_id, self.digest))
        options = self.mfa.begin(self.token, "enroll")
        response = self.authenticator.response("create", options)
        with connection() as conn:
            conn.execute("UPDATE admin_mfa_enrollment SET expires_at=now()-interval '1 second' WHERE account_id=%s",
                         (self.account_id,))
        self.assertFalse(self.mfa.finish(self.token, "enroll", response))
        self.assertEqual(self.summary(self.token), 403)
        with self.assertRaises(PermissionError):
            self.mfa.begin(self.token, "verify")
        with connection() as conn:
            conn.execute("DELETE FROM admin_mfa_enrollment WHERE account_id=%s", (self.account_id,))
        self.enroll()
        fresh = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", fresh)))
        self.assertEqual(self.summary(self.token), 200)

    def test_enrollment_wrong_origin_rejects_registration(self):
        with connection() as conn:
            conn.execute("INSERT INTO admin_mfa_enrollment VALUES (%s,%s,now()+interval '10 minutes')",
                         (self.account_id, self.digest))
        options = self.mfa.begin(self.token, "enroll")
        response = self.authenticator.response("create", options, origin="https://other.example.test")
        self.assertFalse(self.mfa.finish(self.token, "enroll", response))
        self.assertEqual(self.summary(self.token), 403)
        with self.assertRaises(PermissionError):
            self.mfa.begin(self.token, "verify")
        with connection() as conn:
            conn.execute("DELETE FROM admin_mfa_enrollment WHERE account_id=%s", (self.account_id,))
        self.enroll()
        fresh = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", fresh)))
        self.assertEqual(self.summary(self.token), 200)
        self.assertEqual(self.summary(self.other), 403)


    def test_enrollment_without_user_verification_rejected(self):
        with connection() as conn:
            conn.execute("INSERT INTO admin_mfa_enrollment VALUES (%s,%s,now()+interval '10 minutes')",
                         (self.account_id, self.digest))
        options = self.mfa.begin(self.token, "enroll")
        response = self.authenticator.response("create", options, uv=False)
        self.assertFalse(self.mfa.finish(self.token, "enroll", response))
        self.assertEqual(self.summary(self.token), 403)
        with self.assertRaises(PermissionError):
            self.mfa.begin(self.token, "verify")
        with connection() as conn:
            conn.execute("DELETE FROM admin_mfa_enrollment WHERE account_id=%s", (self.account_id,))
        self.enroll()
        fresh = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", fresh)))
        self.assertEqual(self.summary(self.token), 200)
        self.assertEqual(self.summary(self.other), 403)

    def test_enrollment_response_cannot_be_used_for_verification(self):
        with connection() as conn:
            conn.execute("INSERT INTO admin_mfa_enrollment VALUES (%s,%s,now()+interval '10 minutes')",
                         (self.account_id, self.digest))
        options = self.mfa.begin(self.token, "enroll")
        registration = self.authenticator.response("create", options)
        self.assertTrue(self.mfa.finish(self.token, "enroll", registration))
        self.mfa.begin(self.token, "verify")
        self.assertFalse(self.mfa.finish(self.token, "verify", registration))
        self.assertEqual(self.summary(self.token), 403)
        fresh = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", fresh)))
        self.assertEqual(self.summary(self.token), 200)
        self.assertEqual(self.summary(self.other), 403)

    def test_assertion_with_unknown_credential_id_cannot_elevate(self):
        self.enroll()
        options = self.mfa.begin(self.token, "verify")
        response = self.authenticator.response("get", options)
        unknown_id = encode(uuid.uuid4().bytes)
        response["id"] = unknown_id
        response["rawId"] = unknown_id
        self.assertFalse(self.mfa.finish(self.token, "verify", response))
        self.assertEqual(self.summary(self.token), 403)
        self.assertEqual(self.summary(self.other), 403)
        fresh = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", fresh)))
        self.assertEqual(self.summary(self.token), 200)

    def test_tampered_signed_assertion_cannot_elevate(self):
        self.enroll()
        options = self.mfa.begin(self.token, "verify")
        response = self.authenticator.response("get", options)
        response["response"]["signature"] = encode(bytes(64))
        self.assertFalse(self.mfa.finish(self.token, "verify", response))
        self.assertEqual(self.summary(self.token), 403)
        self.assertEqual(self.summary(self.other), 403)
        fresh = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", fresh)))
        self.assertEqual(self.summary(self.token), 200)

    def test_assertion_with_wrong_rp_hash_cannot_elevate(self):
        self.enroll()
        options = self.mfa.begin(self.token, "verify")
        response = self.authenticator.response("get", options)
        client = base64.urlsafe_b64decode(response["response"]["clientDataJSON"] + "===")
        auth_data = hashlib.sha256(b"other.example.test").digest() + bytes([5]) + (1).to_bytes(4, "big")
        response["response"]["authenticatorData"] = encode(auth_data)
        response["response"]["signature"] = encode(self.authenticator.key.sign(
            auth_data + hashlib.sha256(client).digest(), ec.ECDSA(SHA256())))
        self.assertFalse(self.mfa.finish(self.token, "verify", response))
        self.assertEqual(self.summary(self.token), 403)
        self.assertEqual(self.summary(self.other), 403)
        fresh = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", fresh)))
        self.assertEqual(self.summary(self.token), 200)

    def test_assertion_counter_regression_requires_fresh_valid_counter(self):
        self.enroll()
        first = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", first, count=5)))
        # Expire elevation without changing the credential's stored counter.
        with connection() as conn:
            conn.execute("UPDATE admin_mfa_sessions SET expires_at=now()-interval '1 second' WHERE token_hash=%s",
                         (self.digest,))
        stale = self.mfa.begin(self.token, "verify")
        self.assertFalse(self.mfa.finish(self.token, "verify", self.authenticator.response("get", stale, count=4)))
        self.assertEqual(self.summary(self.token), 403)
        self.assertEqual(self.summary(self.other), 403)
        fresh = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", fresh, count=6)))
        self.assertEqual(self.summary(self.token), 200)

    def test_assertion_without_user_presence_cannot_elevate(self):
        self.enroll()
        options = self.mfa.begin(self.token, "verify")
        response = self.authenticator.response("get", options)
        client = base64.urlsafe_b64decode(response["response"]["clientDataJSON"] + "===")
        # Valid signature and UV flag, but no user presence flag.
        auth_data = RP_HASH + bytes([4]) + (1).to_bytes(4, "big")
        response["response"]["authenticatorData"] = encode(auth_data)
        response["response"]["signature"] = encode(self.authenticator.key.sign(
            auth_data + hashlib.sha256(client).digest(), ec.ECDSA(SHA256())))
        self.assertFalse(self.mfa.finish(self.token, "verify", response))
        self.assertEqual(self.summary(self.token), 403)
        self.assertEqual(self.summary(self.other), 403)
        fresh = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", fresh)))
        self.assertEqual(self.summary(self.token), 200)

    def test_assertion_equal_nonzero_counter_cannot_elevate_other_session(self):
        self.enroll()
        first = self.mfa.begin(self.token, "verify")
        self.assertTrue(self.mfa.finish(self.token, "verify", self.authenticator.response("get", first, count=5)))
        other = self.mfa.begin(self.other, "verify")
        self.assertFalse(self.mfa.finish(self.other, "verify", self.authenticator.response("get", other, count=5)))
        self.assertEqual(self.summary(self.other), 403)
        fresh = self.mfa.begin(self.other, "verify")
        self.assertTrue(self.mfa.finish(self.other, "verify", self.authenticator.response("get", fresh, count=6)))
        self.assertEqual(self.summary(self.other), 200)
