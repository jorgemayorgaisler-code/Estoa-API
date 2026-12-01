# Administrative step-up authentication
Keep admin routes unmounted until implemented and tested.
Prefer WebAuthn/passkeys with verified origin and RP ID, or vetted TOTP implementation with encrypted secrets and replay protection. No custom cryptography.
Require existing verified account, explicit revocable grant, fresh second-factor verification bound to session, maximum step-up lifetime 10 minutes (provisional), rate limits and audit.
Enrollment and recovery require separate identity verification. Never log secrets or recovery codes. Revocation and password reset invalidate elevated sessions. No self-grant.
Test missing factor, replay, expired challenge, wrong origin, concurrent use, revoked grant, disabled account, reset and recovery. Choose implementation before adding dependencies.

## Library selection (2026-11-30)
Select Duo Labs py_webauthn (PyPI distribution webauthn==3.0.1, released 2026-09-25, Python >=3.10; CI uses 3.12). Sources: https://pypi.org/project/webauthn/ and https://github.com/duo-labs/py_webauthn . Use the four public generate/verify APIs, require user verification, exact origin and RP ID, one-use session-bound challenges, stored credential public key and sign counter. No custom signature verification. Documentation site examples are v2.2; verify actual pinned API in CI before enabling. Package installation and dependency compatibility remain runtime gates; no admin routes enabled.

## Isolated backend implementation

Apply migration 015 in an isolated database. A test or preview application can construct
`build_admin_router("https://admin.example.test")` with its own canonical HTTPS origin.
Send the session bearer and use `POST /admin/mfa/enroll/begin` followed by
`/admin/mfa/enroll/finish`. Pass the creation options to WebAuthn and send
`{"credential": <serialized PublicKeyCredential>}` on finish. Use the equivalent
`verify/begin` and `verify/finish` paths with WebAuthn authentication options before
calling `GET /admin/summary`. Challenges expire after two minutes, and elevation expires
after ten minutes. Each session needs its own verification.

After independent identity verification, an operator with database access grants
enrollment by inserting the account ID, the selected live session's existing token
digest and a short expiration into `admin_mfa_enrollment`. The digest comes from the
database. The operator does not need the plaintext bearer. Enrollment has one
credential per administrator. To recover an account, the operator invokes
`revoke_credential(account_id)` before authorizing a new enrollment. A grant revocation
also clears enrollment, challenges, credentials, and elevations. Password changes,
password resets and logout revoke the underlying account sessions.

Browser and physical-authenticator acceptance are pending. The public app does not
mount this router.
