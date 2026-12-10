"""Session-bound WebAuthn for the isolated administrative router."""

import json
from urllib.parse import urlsplit

from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    UserVerificationRequirement,
)

from accounts_security import session_digest
from accounts_store import connection


class AdminMFA:
    def __init__(self, origin):
        parsed = urlsplit(origin)
        if not parsed.hostname or origin != f"https://{parsed.hostname}":
            raise ValueError("Expected a canonical HTTPS administrative origin")
        self.origin = origin
        self.rp_id = parsed.hostname

    def begin(self, token, purpose):
        with connection() as conn:
            account_id, digest = lock_admin_session(conn, token)
            credential = get_credential(conn, account_id)
            if purpose == "enroll":
                if credential or not enrollment_allowed(conn, account_id, digest):
                    raise PermissionError("Enrollment authorization required")
                options = generate_registration_options(
                    rp_id=self.rp_id, rp_name="ESTOA", user_id=account_id.bytes,
                    user_name=str(account_id),
                    authenticator_selection=AuthenticatorSelectionCriteria(
                        user_verification=UserVerificationRequirement.REQUIRED),
                    timeout=120000,
                )
            else:
                if not credential:
                    raise PermissionError("Authenticator required")
                options = generate_authentication_options(
                    rp_id=self.rp_id, timeout=120000,
                    allow_credentials=[PublicKeyCredentialDescriptor(id=credential["credential_id"])],
                    user_verification=UserVerificationRequirement.REQUIRED,
                )
            conn.execute("""
                INSERT INTO admin_mfa_challenges VALUES (%s,%s,%s,%s,clock_timestamp()+interval '2 minutes')
                ON CONFLICT (account_id) DO UPDATE SET token_hash=EXCLUDED.token_hash,
                    purpose=EXCLUDED.purpose, challenge=EXCLUDED.challenge, expires_at=EXCLUDED.expires_at
                """, (account_id, digest, purpose, options.challenge))
            return json.loads(options_to_json(options))

    def finish(self, token, purpose, response):
        with connection() as conn:
            account_id, digest = lock_admin_session(conn, token)
            challenge = conn.execute("""
                DELETE FROM admin_mfa_challenges WHERE account_id=%s AND token_hash=%s AND purpose=%s
                AND expires_at>clock_timestamp() RETURNING challenge
                """, (account_id, digest, purpose)).fetchone()
            if not challenge:
                return False
            # Returning on verification failure commits challenge consumption.
            try:
                if purpose == "enroll":
                    return self._enroll(conn, account_id, digest, challenge["challenge"], response)
                return self._verify(conn, account_id, digest, challenge["challenge"], response)
            except (WebAuthnException, ValueError, TypeError, KeyError):
                return False

    def _enroll(self, conn, account_id, digest, challenge, response):
        if get_credential(conn, account_id) or not enrollment_allowed(conn, account_id, digest):
            return False
        verified = verify_registration_response(
            credential=response, expected_challenge=challenge, expected_rp_id=self.rp_id,
            expected_origin=self.origin, require_user_verification=True,
        )
        inserted = conn.execute("""
            INSERT INTO admin_mfa_credentials VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING
            """, (account_id, verified.credential_id, verified.credential_public_key, verified.sign_count))
        if not inserted.rowcount:
            return False
        conn.execute("DELETE FROM admin_mfa_enrollment WHERE account_id=%s", (account_id,))
        audit(conn, account_id, "mfa_enrolled")
        return True

    def _verify(self, conn, account_id, digest, challenge, response):
        credential = get_credential(conn, account_id)
        if not credential:
            return False
        verified = verify_authentication_response(
            credential=response, expected_challenge=challenge, expected_rp_id=self.rp_id,
            expected_origin=self.origin, require_user_verification=True,
            credential_public_key=credential["public_key"], credential_current_sign_count=credential["sign_count"],
        )
        if verified.credential_id != credential["credential_id"]:
            return False
        conn.execute("UPDATE admin_mfa_credentials SET sign_count=%s WHERE account_id=%s",
                     (verified.new_sign_count, account_id))
        conn.execute("""
            INSERT INTO admin_mfa_sessions VALUES (%s,%s,clock_timestamp()+interval '10 minutes')
            ON CONFLICT (token_hash) DO UPDATE SET expires_at=EXCLUDED.expires_at
            """, (digest, account_id))
        audit(conn, account_id, "mfa_verified")
        return True


def lock_admin_session(conn, token, *, exclusive=True):
    if len(token) != 43 or not token.isascii():
        raise PermissionError("Administrative access required")
    digest = session_digest(token)
    # Keep the account lock order consistent with password rotation and reset.
    lock = "FOR UPDATE OF a" if exclusive else "FOR SHARE OF a"
    account = conn.execute("""
        SELECT a.id FROM accounts a JOIN account_sessions s ON s.account_id=a.id
        WHERE s.token_hash=%s AND a.disabled_at IS NULL AND a.email_verified_at IS NOT NULL
        """ + lock, (digest,)).fetchone()
    if not account:
        raise PermissionError("Administrative access required")
    row = conn.execute("""
        SELECT g.account_id FROM account_admin_grants g JOIN account_sessions s ON s.account_id=g.account_id
        WHERE g.account_id=%s AND g.revoked_at IS NULL AND s.token_hash=%s
        AND s.revoked_at IS NULL AND s.expires_at>clock_timestamp() FOR SHARE OF g,s
        """, (account["id"], digest)).fetchone()
    if not row:
        raise PermissionError("Administrative access required")
    return row["account_id"], digest


def get_credential(conn, account_id):
    return conn.execute("SELECT * FROM admin_mfa_credentials WHERE account_id=%s", (account_id,)).fetchone()


def enrollment_allowed(conn, account_id, digest):
    return conn.execute("""
        SELECT 1 FROM admin_mfa_enrollment WHERE account_id=%s AND token_hash=%s
        AND expires_at>clock_timestamp() FOR SHARE
        """, (account_id, digest)).fetchone()


def require_step_up(conn, token):
    account_id, digest = lock_admin_session(conn, token, exclusive=False)
    if not conn.execute("""
        SELECT 1 FROM admin_mfa_sessions WHERE token_hash=%s AND account_id=%s
        AND expires_at>clock_timestamp() FOR SHARE
        """, (digest, account_id)).fetchone():
        raise PermissionError("Administrative verification required")
    return account_id


def revoke_credential(account_id):
    """Operator-only recovery action after out-of-band identity verification."""
    with connection() as conn:
        conn.execute("SELECT id FROM accounts WHERE id=%s FOR UPDATE", (account_id,))
        conn.execute("DELETE FROM admin_mfa_challenges WHERE account_id=%s", (account_id,))
        conn.execute("DELETE FROM admin_mfa_enrollment WHERE account_id=%s", (account_id,))
        deleted = conn.execute("DELETE FROM admin_mfa_credentials WHERE account_id=%s", (account_id,))
        if deleted.rowcount:
            audit(conn, account_id, "mfa_revoked")


def audit(conn, account_id, action):
    conn.execute("INSERT INTO admin_access_audit(account_id,action) VALUES (%s,%s)", (account_id, action))
