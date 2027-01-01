# Commercial closeout — 30 tasks

Status is evidence-based; implemented does not mean deployed.
1. Check latest account CI — verified at 5dd0ae1.
2. Check frontend build — verified at 5dd0ae1.
3. Check private transport CI — verified at 5dd0ae1.
4. Check current safety audit — verified at 5dd0ae1.
5. Check SHOA window CI — verified at ee9180d.
6. Test maintenance disabled gate — verified at 5dd0ae1.
7. Test maintenance production rejection — verified at 5dd0ae1.
8. Test sandbox maintenance invocation — verified at 5dd0ae1.
9. Verify password rotation tests. — verified at 5dd0ae1.
10. Verify reset token invalidation. — verified at 5dd0ae1.
11. Test terms missing file. — verified at 5dd0ae1.
12. Test terms mismatched digest. — verified at 5dd0ae1.
13. Test terms oversized document. — verified at 5dd0ae1.
14. Test terms invalid UTF-8. — verified at 5dd0ae1.
15. Verify terms API response contract. — verified at 5dd0ae1.
16. Verify deletion API response contract. — verified at 5dd0ae1.
17. Test rejected deletion resubmission policy — verified at 5cfae28.
18. Validate admin isolation. — verified at 5dd0ae1.
19. Validate aggregate metrics with fixtures. — verified at 5dd0ae1.
20. Select maintained MFA library and review compatibility — verified locally with Python 3.12.16 and `webauthn==3.0.1`.
21. Implement MFA enrollment and verification — backend verified in isolated PostgreSQL with signed WebAuthn responses from a software authenticator. Physical authenticator and browser acceptance remain open.
22. Test MFA replay and revocation — verified locally for concurrent assertion consumption, session binding, expiration, origin, user verification, signature counter, logout, credential revocation and revoke/regrant.
23. Verify commercial frontend with preview flags enabled — verified at ee9180d.
24. Test mobile account flow.
25. Verify authoritative payment contract.
26. Validate sandbox checkout and webhook.
27. Provision isolated database only with cost approval.
28. Verify backup and restore.
29. Approve final legal text and publish exact digest.
30. Complete release acceptance and obtain launch approval.

No real charges, paid infrastructure or production deployment are authorized by this checklist.

Evidence 2026-11-27: commit 5dd0ae1133627a816414c3e0c653598094f41f6f; accounts run 45998569718 job 140504088968 (75 tests, success); frontend 45998569850, transport 45998569730, safety 45998569812 success. SHOA run 45998569802 in progress. Task 19 covers trial metric deltas; payment metric fixtures still needed before broader dashboard acceptance. No production changes.

Evidence update: accounts run 46000894344 success at 5cfae28; commercial build 46001336688, SHOA 46001336517, accounts 46001336556, safety 46001336592, transport 46001336511 all success at ee9180d. Commercial compilation is not runtime acceptance.

Evidence 2026-11-30: commit a5eeef78101fe4069bb5bf040f0b9f5ceed22a29; accounts run 46431448472 job 141892007972 step 8 succeeded: pg_dump, createdb, pg_restore --exit-on-error, readiness assertion and 76 account tests passed both before and after restore. https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/46431448472/job/141892007972 . Task 28: disposable CI recovery verified; isolated release database recovery and retained-data integrity checks remain pending, so task not closed. Frontend 46431448476, safety 46431448462, transport 46431448466, SHOA 46431448409 all successful. Payment tests passed with fixtures; external sandbox and authoritative contract remain pending. No production changes.

## Acceptance evidence 2026-12-01

- Tasks 20–22. Python 3.12.16, PostgreSQL 16.16 and the pinned WebAuthn library ran the account suite with migration 015. The test authenticator generated an EC key and signed assertions. One of two concurrent submissions succeeded. The public admin isolation test passed.
- Task 24. Both Vite builds passed. Chromium with Playwright iPhone 13 and Pixel 7 profiles passed account submission, login, permanent station selection, trial activation, checkout disabled before consent, logout and viewport width. Preview API responses were synthetic. Physical iOS and Android tests against the isolated API remain open.
- Task 28. Local `pg_dump -Fc`, `createdb`, `pg_restore --exit-on-error` and the migration digest readiness check passed. A disabled synthetic account and its linked `CUR001` entitlement survived. All 81 account tests passed before and after restore, including the checkout guard during an active trial. The recovery rehearsal for the isolated release database remains open.
- Sync verification. Render shows both ESTOA services following `main`. `estoa-api` has automatic deploy off. `estoa-web` deploys on commits to `main`. The workflows matching a development branch push run account and private transport tests.
- GitHub Desktop published `ff7f4a0b33df7716b11e909614e364ea1ff64e9a` to `origin/feature/accounts-foundation`. Local and remote-tracking refs matched after the push.
- GitHub CI for `ff7f4a0` passed Accounts, frontend build, private transport and safety audit. Accounts applied 15 migrations and passed 81 tests both before and after restore. [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/46729810153/job/142937749143), [Frontend build](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/46729809873), [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/46729810076), [Safety audit](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/46729809965).
- SHOA validation for `ff7f4a0` passed all jobs, including aggregate QA, timezone, frontend and read-only production smoke. [SHOA run](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/46729810156).
- Commercial criteria for sign-off. First month free in America/Santiago, no payment method required to activate, and no charge or subscription created on expiry. Once the trial ends, a subscriber must explicitly opt in to ESTOA Premium at CLP 990 per month via Mercado Pago.
- Open for launch. Verify physical mobile devices and authenticators in the isolated preview. Capture Mercado Pago sandbox checkout, webhook delivery and authoritative invoice, payment and period fields. Restore the release database in isolation. Approve the final legal text and digest before publication. Record the launch decision after these checks.

Verified checklist tasks: 22 of 30 (73.3%). Task 21 is partially verified (backend/software authenticator), not closed until physical authenticator and browser acceptance. Open tasks: 21 and 24–30. Release acceptance is pending. Reconciled 2026-12-02 from the existing task-level evidence; no new test execution or acceptance claimed.

## Payment contract research — 2026-12-02

Official Chile reference reviewed: https://www.mercadopago.cl/developers/es/reference/online-payments/subscriptions/overview ; creation schema: https://www.mercadopago.cl/developers/en/reference/online-payments/subscriptions/create-preapproval/post ; subscription notifications: https://www.mercadopago.cl/developers/es/docs/subscriptions/additional-content/your-integrations/notifications/webhooks .

Acceptance matrix for tasks 25–26 (requirements, not test results):
- Trial activation and expiry must not call the provider. Only explicit post-trial consent permits POST /preapproval, with CLP 990 monthly and an account-bound external_reference.
- Reconcile subscription identity via GET /preapproval/{id}; authorization alone is not proof of a settled installment.
- For subscription_authorized_payment, retrieve GET /authorized_payments/{id}; reconcile the linked subscription and payment using GET /v1/payments/{id}. A processed invoice alone is insufficient: declined installments can also be processed. Require confirmed approved payment, matching currency, amount and account linkage before granting paid access.
- Authenticate webhook signature and request identity; retrieve authoritative provider data instead of trusting notification body. Exercise duplicate, reordered, invalid-signature and mismatched-account events without extending access twice.
- Capture redacted sandbox responses for invoice/payment linkage and actual billing-period fields; do not infer paid-through date from notification arrival or subscription authorization. Verify seller and buyer are distinct test identities. Never store credentials or card data in evidence.
- Sources reviewed only; code mapping, live sandbox response schema, period semantics and end-to-end acceptance remain open. No provider calls, charges or production changes. Verified count remains 22/30.

## CI regression and corrective changes — 2026-12-02

- Commit `9a1985f22a17b754a35b31858f013cefcc2f7862`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/46972315378/job/143790121658) ran 82 tests, with one failure and one error. New authoritative payment evidence test passed. Restore step skipped. [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/46972315379) passed.
- `9242a65e4e6bd3d5cc3889141cd20a966a8469ad` corrects the mocked bounded response reader; `f810be966971232bbd1ee3da6180639c494662ab` restores lowercase data ID canonicalization in the HMAC manifest, consistent with existing signature test and provider guidance at https://www.mercadopago.cl/developers/en/docs/wallet-connect/notifications . Subscription-specific sandbox acceptance still required. No fallback signature acceptance added.
- Corrective commits are implemented, not yet CI-verified. Historical checklist count remains 22/30; current account CI is not green until rerun succeeds. No task closed, no provider calls or production deployment.

## Corrective CI verification — 2026-12-02

- [Accounts job 143848145060](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/46988342864/job/143848145060) succeeded: 82 tests passed before and after disposable PostgreSQL restore; logs show pg_dump -Fc, createdb, pg_restore --exit-on-error and database_ready assertion. This supersedes the corrective CI pending status above.
- [Private transport job 143848145290](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/46988342953/job/143848145290) succeeded: both tests passed (insecure origin rejection and no fallback on denial).
- Task 28 remains open for isolated release database recovery; tasks 25–26 remain open for actual sandbox contract evidence. No new task closure; verified count 22/30. No provider calls or production changes in this evidence update.

## Sandbox seller identity hardening — 2026-12-03

- [Accounts job 143949608380](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47017220786/job/143949608380): logs confirm 83 tests passed before and after disposable PostgreSQL restore, including test_unverified_seller_cannot_create_subscription. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47017220768/job/143949608595) conclusion success.
- Commit a251fc461b26bc99eda08f85ae62470ee7fe1cdc rejects malformed, oversized and non-object seller responses and requires tags to be a list (not a substring match). Commit cf3be9726d2ce7e3e2f8a65ae348c8747576b75c adds six mocked malformed response cases; CI verification pending. No external provider calls made in this work.
- Tasks 25–26 remain open for real sandbox evidence; task 28 remains open for release database recovery. Verified count unchanged: 22/30. No production deployment or paid infrastructure.

## Seller hardening CI verification — 2026-12-03

- [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47036813912/job/144014974795) and [private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47036813928/job/144014974582) completed successfully for commit 4f393a1ce72ba125cac96bb8c41ad9ff99029c49. Accounts logs report 84 tests passing. This verifies the mocked seller hardening, not the external sandbox contract. Tasks 25–26 and 28 remain open; verified count 22/30. No provider calls or production changes.

## Positive sandbox seller contract — 2026-12-03

- Commit dbc0e96cc1f79d2660c7ab8d896f131ba4470841 adds a mocked positive-path test: verified test seller identity precedes POST /preapproval, account reference is preserved, monthly CLP 990 and pending status are required, and no card token is supplied. CI execution not yet verified. No provider calls, charges or production changes. Tasks 25–26 remain open; verified count 22/30.

## Positive contract CI verification — 2026-12-03

- Commit dbc0e96cc1f79d2660c7ab8d896f131ba4470841: [accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47050707747/job/144061626549) logs confirm 85 tests passed before and after disposable PostgreSQL restoration, including test_verified_seller_allows_pending_subscription; pg_restore --exit-on-error and database_ready assertion recorded. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47050707986/job/144061626852) concluded success. Mocked contract verified; actual provider acceptance remains open. Verified count 22/30. No provider calls, charges or production changes.

## Render sandbox connectivity — 2026-12-03

- Attempted read-only SQL against existing sandbox database `dpg-dc7j21m7bikc73ftf160-a` (https://dashboard.render.com/d/dpg-dc7j21m7bikc73ftf160-a), requesting current database, server version, read-only status and public table count. Render rejected the connection before SQL execution: external IP allowlist is empty; hosted connector has no allowlistable IP. No database contents were read or modified.
- Keep external access blocked. Recovery acceptance should use an authorized internal-network runner, verify sandbox target identity, create a separate disposable restore target, compare schema/migration digests and synthetic account/entitlement integrity, and record redacted results. Never restore over the source or production. This is a proposed procedure, not an executed recovery.
- Tasks 27–28 remain open; 22/30 verified. No infrastructure purchased, network settings changed, provider calls or production deployment.


## Authoritative sandbox payment probe — 2026-12-03

- Render sandbox deployed opt-in read-only probe commit `c6154a378ff5af022b711aba15a2a11be3abd83d`. Deployment `dep-dc8mlp6tlv9c73dda8j0` became live and startup log at 13:14:12 UTC recorded redacted provider evidence.
- Actual GETs `/preapproval/{id}`, `/authorized_payments/{id}` and `/v1/payments/{id}` returned: subscription authorized; account external_reference matches linked local subscription; authorized-payment subscription ID and payment ID match; approved payment, CLP 990, correct sandbox seller/buyer, zero refunded amount. Next payment date and invoice debit date fields were present. No new checkout or charge occurred.
- These are confirmed live sandbox API fields, not mocked CI results. Precise billing period boundaries and renewal/cancellation semantics, durable ledger reconciliation, access activation, webhook HMAC acceptance and refund/chargeback validation still require implementation and acceptance. Do not infer `access_until` from a notification timestamp or automatically unlock stations on this evidence alone.
- The provider test is read-only and was guarded by sandbox seller credentials, pinned sandbox database hostname and a matched existing subscription. The one-off probe flag should be disabled after evidence capture.
- Formal checklist still 22/30 under the reconciled acceptance rules; task 25 has positive partial sandbox evidence but remains open. No production changes or paid infrastructure.

## Implementation and local acceptance — 2026-12-03

- The initial sandbox invoice debit and next scheduled debit observed on 3 December were `2026-12-02T11:06:02-04:00` and `2027-01-02T11:06:02-04:00`. The local reconciliation uses these boundaries only for the observed subscription, invoice and payment. Other linked sandbox payments can be recorded without granting a paid period. Current approval, matching test identities and CLP 990 monthly terms are required. A cancellation clears paid access, and a refund or chargeback remains revoked on replay. Rejected invoices and repeated signed deliveries were exercised against local PostgreSQL with simulated provider responses. Real webhook delivery, renewal periods and provider-side cancellation/refund acceptance remain open.
- The checkout API and commercial preview require completion of the free month before a customer can explicitly consent to CLP 990 monthly. Six checkout tests passed after this guard was added. The Playwright iPhone 13 and Pixel 7 Chromium profiles both passed registration, email verification, login, permanent station selection, trial activation, simulated expiry, explicit checkout and logout with intercepted API and checkout requests. Physical iOS and Android acceptance remains open.
- PostgreSQL 16.16 applied all 16 migrations. A custom-format dump of a synthetic-only database restored into a new empty local database using `pg_restore --exit-on-error --single-transaction`. Migration digest readiness and the retained account, station, admin grant, subscription, invoice and refunded payment checks passed. The [Render sandbox recovery procedure](render-sandbox-recovery.md) requires an authorized runner with private-network access to the sandbox and an isolated restore target.
- Local backend verification recorded 121 passing tests with the final checkout guard. The 22-test safety audit, two frontend builds, two private transport tests, two emulated browser tests and both static frontend contract checks passed. WebAuthn enrollment, authentication, revocation and operator-assisted recovery passed using a software authenticator. Browser and physical authenticator acceptance remain open.
- Starting revision `12222c3` had successful [Accounts](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47119969943) and [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47119969972) runs.
- Published code revision `1709678` passed [Accounts](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47139622861/job/144371198333) with 121 backend tests and 93 account tests after the disposable restore. [Frontend](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47139622864/job/144371199824) passed both builds and both Chromium mobile profiles. [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47139622834) and the [current safety audit](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47139640131) passed.

Verified checklist tasks remain **22 of 30 (73.3%)**. Tasks 21 and 24–30 remain open. The evidence above covers local implementation and tests, plus the previously recorded read-only sandbox contract evidence.

## Live sandbox evidence review — 2026-12-03

- The Render deployment of revision `12222c3` finished at 13:51:59 UTC. Its startup log at 13:51:58 UTC recorded `paid_active=true` with verified expiry `2027-01-02T15:06:02+00:00`. The two earlier provider probe entries recorded approved payment evidence, including the linked invoice debit and next scheduled debit. This verifies activation for the first observed sandbox payment on that revision. The newest reconciliation code and migration 016 were exercised in GitHub Actions and await acceptance on the hosted sandbox. [Render sandbox deployment](https://dashboard.render.com/web/srv-dc7j1hmtlv9c738h5k0g/deploys/dep-dc8n7a7f3r2c73fdvfig).
- The Render request-log query returned zero entries for `/payments/webhook` in the queried log window. Provider delivery and retry acceptance remain open. The latest API deployment on Render uses `12222c3`; the sandbox API follows `feature/accounts-foundation` with automatic deployments disabled.
- Direct HTTPS checks on the hosted sandbox returned 200 from `GET /ready`, 401 from `GET /accounts/me` without a session and 401 `Invalid signature` for a synthetic unsigned `POST /payments/webhook?data.id=0`. This verifies the live rejection path. The first `GET /health` attempt timed out.
- A read-only query to the sandbox database was rejected before execution because its external IP allowlist is empty. The existing API is on a Free web service, which does not provide shell or SSH access. The recovery rehearsal still requires a private runner with authorized access or an authorized logical archive suitable for a disposable restore. [Render sandbox database](https://dashboard.render.com/d/dpg-dc7j21m7bikc73ftf160-a) · [Render shell compatibility](https://render.com/docs/ssh#compatible-service-types).

## CI evidence — b8ffc86

- 2026-12-03: [Accounts](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47185231499/job/144535231929) succeeded; previously inspected logs recorded 124 backend tests and 96 account tests after disposable restore. [SHOA run](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47185231452) now confirms all four jobs successful, including aggregate QA, timezone, frontend and read-only production smoke. This is regression evidence, not physical-device, hosted recovery or provider webhook acceptance. Verified count remains 22/30; tasks 21 and 24–30 remain open.


## MFA expiry regression CI — 2026-12-04

- Commit `1f90a40d8a455dacf4b1938b7a7da7d8fdf9f79f`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47340221540/job/145065836225) succeeded. Logs confirm 125 tests passed before and 97 after disposable PostgreSQL restore, including `test_expired_step_up_requires_new_assertion` in both passes. Restore used `pg_restore --exit-on-error` and `database_ready()` assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47340221537/job/145065836242) concluded success.
- Software regression verified; physical authenticator and hosted recovery acceptance remain open. Verified count remains 22/30. No production changes or provider calls in this evidence update.

## MFA challenge replacement regression — 2026-12-04

- Commit `2dfeba4ce7c28f352af3e25e6b0fd980f0beae67` adds `test_replaced_challenge_cannot_authenticate`: superseded challenge rejected, no administrative elevation, failed attempt consumes current challenge, fresh assertion restores access. Implementation only; CI result not yet verified. Physical authenticator acceptance remains open. Verified count 22/30. No provider calls, production deployment or infrastructure changes.

## CI dependency regression — 2026-12-04

- [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47421332738/job/145350339039) ran 126 tests with 40 errors. Logs show FastAPI telemetry `get_logger()` signature TypeError; OpenTelemetry API changed from 1.45.3 in the last passing job to 1.46.0, while FastAPI and Starlette versions remained unchanged. Private transport run 47421332763 succeeded.
- Commit `2f3c970700ceecb0aa1dbdf958709cb7279a315d` temporarily pins opentelemetry-api to the last passing version 1.45.3. Corrective CI not yet verified; do not claim the new MFA test or restoration passed. Revisit pin when upstream compatibility is established. Verified historical count 22/30; no production changes or provider calls.

## Corrective dependency CI verification — 2026-12-04

- Commit `2f3c970700ceecb0aa1dbdf958709cb7279a315d`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47429141196/job/145377528785) succeeded. Raw logs confirm installation of opentelemetry-api==1.45.3, 126 tests passed before and 98 after disposable PostgreSQL restore, including `test_replaced_challenge_cannot_authenticate` in both passes. Restore used `pg_restore --exit-on-error` and `database_ready()` assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47429140921/job/145377528315) concluded success. This supersedes the pending corrective CI status for that revision. Physical authenticator, hosted recovery and external provider acceptance remain open. Verified count 22/30; no production changes or provider calls in this evidence update.


## MFA wrong-key regression CI — 2026-12-05

- Commit `4ab3dac07f40d9808d579025eef7b524bcbb8ff3`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47583211871/job/145872197037) succeeded. Raw logs confirm 127 tests passed before and 99 after disposable PostgreSQL restore, including `test_wrong_private_key_cannot_elevate_session` in both passes. Restore used `pg_restore --exit-on-error` and `database_ready()` assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47583211861/job/145872196932) concluded success. Physical authenticator, hosted recovery and external provider acceptance remain open. Verified count 22/30. No production changes or provider calls in this evidence update.

## MFA revocation regression CI — 2026-12-06

- Revision `3d7720ec7aa18d1460e5c6224d02cdda77ee6866`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47623411569/job/145999371250) completed successfully; decoded logs confirm 128 tests passed before and 100 after disposable PostgreSQL restore, with `pg_restore --exit-on-error` and `database_ready()` assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/47623411519/job/145999371397) concluded success.
- This is automated regression evidence, not physical authenticator acceptance or hosted database recovery. Verified count remains 22/30; tasks 21 and 24–30 remain open. No production changes or provider charges in this evidence update.

## MFA logout during pending assertion — 2026-12-08

- Commit `fe3e05eeb972f18ea639fd4b19c93eb10deb4b1d` adds `test_logout_between_challenge_and_assertion_denies_access`: a signed assertion prepared before logout must be rejected after session revocation; neither session gains administrative access. Test implementation only; CI not yet verified. Tasks 21 and 24–30 remain open; verified count 22/30. No provider calls, production deployment or infrastructure changes.

## MFA logout regression CI — 2026-12-09

- Revision `fe3e05eeb972f18ea639fd4b19c93eb10deb4b1d`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/48210520709/job/147985252331) succeeded. Decoded logs confirm 129 tests passed before and 101 after disposable PostgreSQL restore, including `test_logout_between_challenge_and_assertion_denies_access` in both passes. Restore used `pg_restore --exit-on-error` and `database_ready()` assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/48210520725/job/147985252513) concluded success. This supersedes the pending CI status above, not physical authenticator or hosted recovery acceptance. Verified count remains 22/30. No production changes or provider calls in this evidence update.

## MFA session expiry corrective CI — 2026-12-09

- Revision `a05a837d25198c362484fbde40075252b2c317ab`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/48394004282/job/148625272291) succeeded. Decoded logs confirm 130 tests passed before and 102 after disposable PostgreSQL restore, including `test_expired_session_between_challenge_and_assertion_denies_access` in both passes and `database_ready()` assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/48394004377/job/148625272374) concluded success. Corrective CI verified; physical authenticator and hosted recovery acceptance remain open. Verified count remains 22/30; tasks 21 and 24–30 remain open. No provider calls, production deployment or infrastructure changes in this evidence update.

## MFA enrollment expiry regression — 2026-12-10

- Commit `44f5262ef7525c2c71023dce42d7644ba45c1c97` adds `test_expired_enrollment_authorization_rejects_signed_registration`: reject a signed registration after operator authorization expires, deny administrative access, then require fresh authorization and assertion. Test implementation only; CI not yet verified. Tasks 21 and 24–30 remain open; verified count 22/30. No provider calls, production deployment or infrastructure changes.

## MFA enrollment expiry CI — 2026-12-10

- [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/48636311448/job/149473507158): decoded logs confirm the signed registration expiry regression passed before and after disposable PostgreSQL restoration.  [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/48636311338) succeeded. Physical authenticator and hosted recovery remain open; verified count 22/30. No provider calls or production changes.

## MFA registration origin regression — 2026-12-13

- Commit `7334d782021769b2f752949192bfc737b4f99d9a` adds `test_enrollment_wrong_origin_rejects_registration`: reject registration from an unexpected origin, deny administrative access, then require fresh enrollment and assertion; other session remains unauthorized. Implementation only; CI not yet verified. Verified count remains 22/30; tasks 21 and 24–30 remain open. No provider calls, production deployment or infrastructure changes.

## MFA registration origin CI — 2026-12-13

- Revision `7334d782021769b2f752949192bfc737b4f99d9a`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49075059258/job/150957041590) succeeded. Decoded logs confirm 132 tests passed before and 104 after disposable PostgreSQL restoration, including `test_enrollment_wrong_origin_rejects_registration` in both passes and `database_ready()` assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49075059170/job/150957041527) concluded success. This supersedes the pending CI status above, not physical authenticator or hosted recovery acceptance. Verified count remains 22/30. No provider calls or production changes in this evidence update.

## MFA enrollment user verification — 2026-12-13

- Commit `b01be8fa564b432d656fc3f01adda7fef4ca2be9` adds `test_enrollment_without_user_verification_rejected`: reject registration without UV, deny elevation, require fresh enrollment and assertion. Implementation only; CI pending. Verified count 22/30; no provider calls or production changes.

## MFA enrollment user verification CI — 2026-12-13

- [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49090853880/job/151006787528): decoded logs record 133 tests before and 105 after disposable restore, including `test_enrollment_without_user_verification_rejected` passing in both runs. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49090853842/job/151006787113) succeeded. Physical authenticator and hosted recovery acceptance remain open; verified count 22/30. No provider calls or production changes.

## CI evidence and MFA cross-ceremony regression — 2026-12-14

- Revision `c82d315a2151efe4a470bb4a73d60cf795ba3876`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49290530560/job/151656494355) succeeded; decoded logs show 135 tests before and 107 after disposable restore, with database_ready() assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49290530647/job/151656494827) concluded success.
- Commit `336569bc528a17fcd9fcc2b4718fb88a45c3afec` adds `test_enrollment_response_cannot_be_used_for_verification`: reject registration replay as an assertion, require fresh authentication, and deny elevation of the other session. Implementation only; CI pending. No task closed; verified count 22/30. No provider calls, production deployment or infrastructure changes.

## MFA cross-ceremony regression CI — 2026-12-14

- [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49356355508/job/151891124495): decoded logs confirm 136 tests passed before and 108 after disposable PostgreSQL restore, including `test_enrollment_response_cannot_be_used_for_verification` in both passes. Restore command uses `pg_restore --exit-on-error` and readiness assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49356355939/job/151891125617) concluded success. This supersedes the pending CI status above; physical authenticator and hosted recovery remain open. Verified count 22/30. No provider calls, production deployment or infrastructure changes.

## MFA unknown credential regression CI — 2026-12-15

- Revision `7f6b87212372c3ecfce8e4f80b234ccdd5225f11`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49468452744/job/152282561862) succeeded. Decoded logs confirm 137 tests passed before and 109 after disposable restore, including `test_assertion_with_unknown_credential_id_cannot_elevate` in both passes and `database_ready()` assertion. [Private transport run](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49468452739) concluded success. Physical authenticator and hosted recovery acceptance remain open; verified count 22/30. No provider calls or production changes in this evidence update.

## Hosted sandbox and CI recheck — 2026-12-15

- [Accounts job 152309624488](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49476609628/job/152309624488): decoded logs record 137 tests passing in 22.210s and 109 tests passing in 5.962s after restore. These are existing CI results, not a new run.
- Render inventory confirms the existing PostgreSQL 16 sandbox is available, Free, with expiration 2026-12-31T20:41:42Z and empty external IP allowlist. A fresh read-only SQL attempt was rejected before execution. The connector now advertises fixed egress addresses, but opening external access would not establish private-network acceptance; no networking changes made. The API sandbox remains Free, follows feature/accounts-foundation, and automatic deployment is disabled.
- Render log query for /payments/webhook from 2026-12-08T00:00:00Z through 2026-12-15T15:07:00Z returned zero entries and hasMore=false. This is not proof of provider delivery or absence outside the queried window.
- Tasks 21 and 24–30 remain open; verified count 22/30. No provider calls, charges, infrastructure purchases or production changes. Sandbox expiry is a time-sensitive recovery risk; no renewal authorized.


## MFA tampered signature and CI infrastructure failure — 2026-12-16

- Revision `646fb6c2d56f4f0e1d193630e2736fbd0ed77f42` adds a tampered assertion signature regression. [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49905137978/job/153802730269) failed during container initialization: Docker Hub token endpoint returned HTTP 429 on three attempts to pull postgres:16. Checkout, migrations, tests and restore were skipped. [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49905137967) succeeded. Failed jobs rerun requested successfully; outcome pending.
- Fresh read-only Render SQL attempt rejected before execution because external IP allowlist is empty. No network settings changed. Verified count remains 22/30; tasks 21 and 24–30 open. No production deployment, provider charges or infrastructure purchases.


## MFA tampered signature corrective CI — 2026-12-16

- Rerun of revision `646fb6c2d56f4f0e1d193630e2736fbd0ed77f42`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/49905137978/job/153845395710) succeeded. Raw logs confirm 138 tests passed in 28.600s and 110 after disposable PostgreSQL restore in 5.998s, including `test_tampered_signed_assertion_cannot_elevate` in both passes, `pg_restore --exit-on-error` and `database_ready()` assertion. The previous registry HTTP 429 no longer blocks this run. Accounts and Private transport workflows for evidence revision `afcf296a781b2770bf59ae3866a06f7bcc4ea66f` also concluded success.
- Render sandbox webhook request log query for 2026-12-16T22:07:00Z through 23:07:00Z returned zero entries, hasMore=false. Authentic delivery remains unverified. Physical authenticator and hosted recovery acceptance remain open; verified count 22/30. No provider calls, charges, network changes or deployments in this evidence update.

## MFA relying-party binding regression — 2026-12-17

- Commit `2ec2253a17c7686bcc82d6b62f8a43bfdc9f0eb4` adds `test_assertion_with_wrong_rp_hash_cannot_elevate`: valid cryptographic signature with incorrect RP ID hash must be rejected; neither session gains elevation; a fresh valid assertion succeeds. Implementation only; CI pending.
- Render sandbox PostgreSQL inventory confirms available PostgreSQL 16, empty external IP allowlist and expiry 2026-12-31T20:41:42Z. Sandbox API log query 2026-12-17T18:07:00Z–19:07:00Z returned zero entries, hasMore=false. No authentic webhook or hosted restore acceptance claimed.
- Verified count remains 22/30; tasks 21 and 24–30 open. No provider calls, charges, infrastructure purchases, network changes or production deployment.

## MFA relying-party binding CI — 2026-12-17

- [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50134338758/job/154589721717): decoded logs record 139 tests before and 111 after disposable PostgreSQL restore, including `test_assertion_with_wrong_rp_hash_cannot_elevate` passing in both runs. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50134338810/job/154589721381): both transport tests passed. This supersedes the pending CI status above, not physical authenticator or hosted recovery acceptance.
- Render inventory rechecked: PostgreSQL 16 available, free, external allowlist empty, expiry 2026-12-31T20:41:42Z. Verified count remains 22/30; tasks 21 and 24–30 open. No provider calls, charges, network changes or production deployment.

## MFA signature counter regression — 2026-12-17

- Commit `9178efe452526b599e087e9685dd5f03289accb1` adds a regression for a decreasing nonzero WebAuthn signature counter after step-up expiry, requiring denial and a fresh increasing counter. Implementation only; CI not yet verified.
- Render inventory confirms available PostgreSQL 16, empty external allowlist, expiry 2026-12-31T20:41:42Z. Sandbox API logs 2026-12-18T01:07:00Z–02:07:00Z returned zero entries, hasMore=false. No hosted recovery or authentic webhook acceptance claimed.
- Verified count remains 22/30; no provider calls, charges, network changes or production deployment.

## MFA signature counter CI — 2026-12-18

- [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50206839982/job/154841295285) succeeded; decoded logs confirm 140 tests before and 112 after disposable PostgreSQL restoration, including `test_assertion_counter_regression_requires_fresh_valid_counter` in both passes and the database readiness assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50206839934/job/154841295189) succeeded (2 passed, 0 failed).
- Render inventory confirms PostgreSQL 16 available, free, empty external allowlist, expiry 2026-12-31T20:41:42Z. Sandbox API logs 2026-12-18T02:07:00Z–03:07:00Z returned zero entries, hasMore=false.
- Verified count remains 22/30. Physical authenticator, hosted recovery and authentic webhook acceptance remain open. No provider calls, charges, network changes or production deployment in this evidence update.

## MFA user presence regression — 2026-12-18

- Commit `1516e627ba25298075e47c92fdd6ba16c1317610` adds `test_assertion_without_user_presence_cannot_elevate`: a correctly signed assertion with UV but without UP must be rejected; both sessions remain unauthorized and a fresh valid assertion succeeds. Implementation only; CI acceptance pending.
- Render inventory confirms PostgreSQL 16 available, free, empty external allowlist, expiry 2026-12-31T20:41:42Z. Sandbox API logs 2026-12-18T21:07:00Z–22:07:00Z returned zero entries, hasMore=false.
- Verified count remains 22/30. No provider calls, charges, network changes or production deployment. Physical authenticator and hosted recovery remain open.

## MFA user presence CI — 2026-12-18

- [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50398540027/job/155494673064) succeeded for revision `3aa5d934780dbd6c73b4cdb2a8a7dcc33da08cf7`: decoded logs confirm 141 tests before and 113 after disposable restoration, including `test_assertion_without_user_presence_cannot_elevate` in both passes and database readiness assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50398540126/job/155494673541) succeeded. Both jobs warn about Node 20 actions; migration to Node 24 actions remains pending.
- Render inventory confirms PostgreSQL 16 available, free, external allowlist empty, expiry 2026-12-31T20:41:42Z. Sandbox logs 2026-12-18T22:07:00Z–23:07:00Z returned zero entries, hasMore=false. Verified count remains 22/30; physical authenticator, hosted recovery and authentic webhook acceptance remain open. No provider calls, charges, network changes or production deployment.

## CI runtime maintenance — 2026-12-18

- Accounts run 50407608446, job 155525677573, succeeded with 141 tests before and 113 after disposable restore; private transport run 50407608576 succeeded. Raw accounts logs confirmed Node 20 deprecation warning. https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50407608446/job/155525677573
- Commit `09ca3c83afd277f29120558d30c96c791b3b784a` updates accounts workflow checkout to v6 and setup-python to v6 (Node 24); no application or deployment changes. New CI acceptance pending. Other workflows not updated in this change.
- Render sandbox database available, external allowlist empty, expiry 2026-12-31T20:41:42Z; sandbox API logs empty in 2026-12-18T23:07Z to 2026-12-19T00:07Z. Hosted recovery remains open. Verified count 22/30; no new task closure, provider calls or production changes.


## CI runtime maintenance verification — 2026-12-18

- Accounts run 50415665481, job 155552901260, succeeded with checkout v6 and setup-python v6. Decoded logs confirm 141 tests passed, pg_restore --exit-on-error, database_ready assertion and 113 tests passed after disposable restore. https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50415665481/job/155552901260 . Private transport run 50415665519 also succeeded.
- Commit `17ce6237981fbc7c9c6636efa8f67e32e4f2c585` updates private transport checkout and setup-node to v6, disables unnecessary package-manager caching, retains Node 22 test runtime and existing test command. CI not yet listed for this commit; implementation only.
- Render sandbox PostgreSQL available, free, external allowlist empty, expiry 2026-12-31T20:41:42Z. Sandbox API logs 2026-12-19T00:07Z–01:07Z returned zero entries, hasMore=false. Hosted recovery remains open. Verified count 22/30; no new task closure, provider calls, charges, network changes or production deployment.

## Private transport CI runtime verification — 2026-12-18

- Revision `41018492becfb820221747a07123882d6047d293`: [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50423078484/job/155577881950) succeeded with checkout v6 and setup-node v6; raw logs show 2 passed, 0 failed. [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50423078415/job/155577881416) succeeded with 141 tests before and 113 after disposable restore, pg_restore --exit-on-error and database_ready assertion. This verifies the previous workflow maintenance, not hosted recovery or physical acceptance.
- Render inventory confirms available free PostgreSQL 16, empty external allowlist, expiry 2026-12-31T20:41:42Z. Sandbox logs 2026-12-19T01:07Z–02:07Z returned zero entries, hasMore=false. Verified count remains 22/30; no provider calls, charges, network changes or production deployment.

## MFA equal-counter cross-session regression — 2026-12-19

- Commit `7bb79a725e193e9feefcad10b466ece24162f2dc` adds `test_assertion_equal_nonzero_counter_cannot_elevate_other_session`: reject an equal nonzero counter in a second session and require a fresh increasing counter. Reference: https://www.w3.org/TR/webauthn-3/ section 6.1.1. Implementation only; CI acceptance pending. Verified count remains 22/30. No production deployment, provider calls or infrastructure changes.

## MFA equal-counter cross-session CI — 2026-12-19

- [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50563133676/job/156017992296) concluded success, including full unittest discovery and disposable database restore/account rerun steps. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50563133655/job/156017992264) concluded success. Job metadata verified; individual test output and counts not independently inspected in this run.
- Render PostgreSQL logs at 2026-12-20T02:07:00Z confirm authenticated TLS 1.3 connection, not hosted backup or restore. Verified count remains 22/30; tasks 21 and 24–30 remain open. No provider calls, charges, network changes or production deployment.

## Pending subscription contract regression — 2026-12-20

- Commit `dca58e206bb4f30b612eca9c4c770e74bd205b93` adds two mocked payment tests: pending checkout excludes card token, account money, associated plan and provider-managed trial; invalid sandbox buyer override must not call the provider. Reference: https://www.mercadopago.cl/developers/es/reference/online-payments/subscriptions/create-preapproval/post . Implementation only; CI pending. No task closed; verified count 22/30. No provider calls, charges or production changes.

## Pending subscription contract CI — 2026-12-20

- Revision `2ec00e0067324ad6cc9264efe568a380596a722c`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50579116123/job/156068061986) succeeded. Raw logs confirm 144 tests before and 116 after disposable database restore, including `test_invalid_sandbox_buyer_override_never_calls_provider` and `test_pending_contract_has_no_payment_method_or_provider_trial` in both passes; database readiness assertion recorded. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50579116192/job/156068062112) reports 2 passed, 0 failed. Mocked contract verified, not external provider acceptance. Verified count remains 22/30; tasks 21 and 24–30 open. No provider calls, charges or production changes in this evidence update.

## Provider read-only endpoint regression — 2026-12-20

- Commit `f58e8635beabcbb098f7f72cd29cbc67e22d39de` adds a mocked regression rejecting mutation requests to seller identity, subscription detail/search, authorized installment and payment endpoints before opening a connection. Implementation only; CI pending. Prior revision ecad3f4 Accounts run 50584275023 and Private transport run 50584275022 both concluded success (run metadata). Verified count remains 22/30. No provider calls or production changes.

## Provider read-only endpoint CI — 2026-12-20

- Revision `37907059c947ac04389111126279e632e379c682`: [Accounts run](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50594713543) and [Private transport run](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50594713534) completed successfully (workflow metadata; individual test logs not inspected).
- PostgreSQL sandbox logs at 08:07 UTC show authenticated TLS 1.3 connection and orderly disconnection, not backup or restore evidence.
- Official subscription notification reference https://www.mercadopago.cl/developers/es/docs/subscriptions/subscription-notifications confirms routing to the application that created the resource and authoritative GET reconciliation. Authentic delivery remains open. Verified count 22/30; no provider calls or production changes.

## Authoritative resource GET regression — 2026-12-20

- Commit `9508d83f6c9570d17da9ccbf95ce1f05ef0a1ffb` adds mocked GET and path-injection rejection checks for subscription, authorized installment and payment resource helpers. Implementation only; CI pending.
- Revision `c815fbd01b2473ccf955eb942ab3dba8ee383ef5`: [Accounts](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50600009593) and [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50600009610) concluded success (workflow metadata).
- Render PostgreSQL logs at 09:07 UTC confirm authenticated TLS 1.3 session, not hosted restore. Official webhook reference reviewed: https://www.mercadopago.cl/developers/es/docs/subscriptions/additional-content/your-integrations/notifications/webhooks . Verified count remains 22/30; no provider calls, charges, network changes or production deployment.

## Authoritative resource GET CI — 2026-12-20

- Revision `234bb6800390bc00300594683f0c521a5b45a060`: [Accounts](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50605658518) and [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50605658525) completed successfully (workflow metadata; individual logs not inspected).
- PostgreSQL sandbox logs at 10:07 UTC confirm authenticated TLS 1.3 session, not hosted recovery. Subscription-specific notification reference https://www.mercadopago.cl/developers/es/docs/subscriptions/subscription-notifications confirms test notifications route to the test seller application and authoritative resource reads are required. No authentic delivery established. Verified count remains 22/30; no provider calls, charges, network changes or production deployment.

## 2026-12-20 08:07 CLST — authoritative read seller gate

- Accounts run [50611412563](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50611412563) and private transport run [50611412477](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50611412477) completed successfully for 258384492dd36ab800f1634f6916236f238476bb; individual logs not inspected.
- Commit 89327ca0989b7cc2d134bc85017492f3ce7a0c8c adds three mocked cases ensuring APP_USR authoritative reads stop at seller identity verification for a wrong test seller. CI not yet verified.
- Render logs at 11:07 UTC confirm authenticated TLS 1.3 connection only, not recovery. No provider calls, production changes or network changes. Verified count remains 22/30.

## Seller gate CI and recovery deadline — 2026-12-20 09:07 CLST

- Revision `416d16cb4761ed3465b0a2bcf1f23484e1ef9689`: [Accounts](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50617226589) and [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50617226647) completed successfully (workflow metadata; individual test logs not inspected).
- Render PostgreSQL logs at 12:07 UTC confirm authenticated TLS 1.3 connection and disconnection after 3.097 seconds, not backup or restore. Official Render documentation https://render.com/docs/postgresql-backups confirms free instances require manual pg_dump for logical backup; https://render.com/docs/free confirms expiration makes the database inaccessible. Existing recorded deadline 2026-12-31T20:41:42Z. No network changes, provider calls or production deployment. Verified count remains 22/30.

## Provider response boundary regression — 2026-12-20 10:07 CLST

- Revision 58ae92f22034e0f0009e61944b44ee19b279b5d6: [Accounts](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50623012229) and [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50623012258) concluded success (workflow metadata).
- Commit 2d2be973cca550c8d84e8fa436267f22978a4632 adds mocked exact response size boundary, oversized response, invalid encoding and non-object JSON checks. Implementation only; CI pending.
- Latest five PostgreSQL logs show authenticated TLS 1.3 connection and disconnection after 3.101 seconds at 13:07 UTC; not recovery evidence. Log query has additional pages. Subscription webhook reference reviewed: https://www.mercadopago.cl/developers/es/docs/subscriptions/additional-content/your-integrations/notifications/webhooks . Verified count remains 22/30. No provider calls, charges, network changes or production deployment.

## Response boundary CI and recovery access — 2026-12-20 11:07 CLST

- Revision `931eb259a3e9e7aa4c2efceae3809d927e9e06bb`: [Accounts](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50629191193) and [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50629191224) concluded success (workflow metadata, individual logs not inspected).
- Three PostgreSQL logs at 14:07 UTC confirm authenticated TLS 1.3 session and disconnection after 3.098 seconds. Read-only SQL probe rejected before execution because external IP allowlist is empty. No network settings changed. Local encrypted export remains necessary; Render free database backup limitations reconfirmed at https://render.com/docs/postgresql-backups . No hosted recovery acceptance claimed.
- Verified count remains 22/30. No provider calls, charges, infrastructure purchases or production deployment.

## Detailed CI log verification — 2026-12-20

- Revision `463b6662cb834819c1743705ab11754d90256ccd`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50635334386/job/156243178101) decoded logs confirm 148 tests passed before and 120 after disposable database restore; `test_provider_response_size_boundary_and_invalid_encoding` passed in both runs. Restore used `pg_restore --exit-on-error` and `database_ready()` assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50635334181/job/156243178085) logs confirm 2 passed, 0 failed.
- Render sandbox logs at 17:07 UTC confirm authenticated TLS 1.3 connection and normal disconnection; no hosted dump or restore evidence. No new test execution, provider calls, network changes or production deployment in this review. Tasks 21 and 24–30 remain open; verified count 22/30.

## Subscription search regression — 2026-12-20 23:07 CLST

- Commit `6d1edfb35485f7868552a97306fb50ef51b21475` adds mocked read-only subscription search coverage, including query preservation and rejection of fragments and queries on individual resources. CI verification pending; no external provider calls.
- Previous revision 9f27d61: [Accounts](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50654596487) and [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50654596516) success (workflow metadata).
- Three Render PostgreSQL logs at 2026-12-21 02:07 UTC confirm authenticated TLS 1.3 session and disconnection after 3.022 seconds, not recovery. No network changes or production deployment. Verified count remains 22/30.

## Subscription search CI and encoded filters — 2026-12-21 00:07 CLST

- Revision f9e357c73c20bac5568afd33f770c7dc0ee2c6b4: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50712068768/job/156484590887) raw logs confirm 149 tests before and 121 after disposable restore, including test_provider_search_query_is_read_only in both passes and database_ready assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50712068774/job/156484590982) reports 2 passed, 0 failed.
- Commit c6b726cd3b32970434f079c55c36e13a3f22e952 adds mocked encoded payer email, status, sorting and pagination search regression; implementation only, CI pending. Reference: https://www.mercadopago.cl/developers/es/reference/online-payments/subscriptions/search-preapproval/get .
- Three Render PostgreSQL logs at 03:07 UTC confirm authenticated TLS 1.3 session and normal disconnection after 3.091 seconds; not hosted recovery evidence. Verified count remains 22/30. No provider calls, charges, network changes or production deployment.

## Subscription search seller gate — 2026-12-21 01:07 CLST

- Revision c6b726cd3b32970434f079c55c36e13a3f22e952: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50718969304/job/156506556184) completed successfully, including unittest discovery and disposable restore steps (job metadata; raw test counts not inspected). [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50718969286) completed successfully.
- Commit 07a99fc7bc5185eb0004905ed1be6fd7d1d2f05e adds mocked subscription search seller gate regression: wrong seller stops before search; verified test seller permits GET only. CI pending. Official contract: https://www.mercadopago.cl/developers/es/reference/online-payments/subscriptions/search-preapproval/get .
- Render PostgreSQL logs at 04:06:59–04:07:02 UTC confirm authenticated TLS 1.3 connection and disconnection after 3.008 seconds; not hosted backup or restore evidence. No provider calls, charges, network changes or production deployment. Verified count remains 22/30; tasks 21 and 24–30 open.

## Transport regression — 2026-12-21 07:07 America/Santiago

- Commit `2f6abc1440a04e2d93c7e8ef70ce0b65e781efc3` adds a mocked regression for explicit empty proxy configuration, redirect rejection handler and 15-second timeout even with HTTPS_PROXY set. No provider calls; CI not yet verified.
- Accounts run 50725816270 and private transport run 50725816238 for 07a99fc returned completed/success. Render sandbox logs at 10:07 UTC show authenticated TLS 1.3 session, not backup evidence. Verified count 22/30; no task closed, no production changes.

## Redirect error regression and transport CI — 2026-12-21 09:07 CLST

- Revision 2f6abc1440a04e2d93c7e8ef70ce0b65e781efc3: [Accounts](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50776925721) and [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50776925565) completed successfully (workflow metadata, individual test logs not inspected).
- Commit 558a3f4852bf857e907d7b358aecc5ac6ef66c26 adds mocked HTTP 302 error sanitization, response closure and single-request assertion. Implementation only; CI pending.
- Render logs at 12:07 UTC confirm authenticated TLS 1.3 session and normal disconnection, not hosted recovery. Free database manual export requirement reconfirmed at https://render.com/docs/postgresql-backups . Verified count 22/30; no task closed, no provider calls, charges, network changes or production deployment.

## CI and seller failure regression — 2026-12-21 10:07 Chile

- Revision 558a3f4852bf857e907d7b358aecc5ac6ef66c26: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50797133595/job/156761743086) logs confirm 153 tests before and 125 after disposable restore; test_provider_redirect_error_is_sanitized passed in both suites; pg_restore --exit-on-error and database_ready assertion recorded. [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50797133600) concluded success.
- Commit 01301b19c7aff940aa1f163ec66a833e1a811fa6 adds mocked seller HTTP 401/403/429/503 cases asserting no checkout POST, sanitized errors and closed response body. CI pending; no provider calls.
- Render sandbox logs at 13:07 UTC show authenticated TLS 1.3 connection and disconnection after 3.006 seconds; not backup evidence. Hosted export remains pending. Official free database limitations: https://render.com/docs/free and https://render.com/docs/postgresql-backups .
- No task closed; 22/30 verified. No production changes, real charges, network changes or paid infrastructure.

## Strict provider JSON and CI — 2026-12-21 14:07 CLST

- Revision 01301b19c7aff940aa1f163ec66a833e1a811fa6: Accounts run 50807491024 and Private Transport run 50807490881 completed successfully (workflow metadata verified in this run).
- Commits 4ecd31623e9c472ce3417240d6d7265a3937e356 and e3ae738cb145aa2158a9af85d3e0bd403c67b8d7 reject non-standard NaN and Infinity JSON constants in provider responses and add three mocked regression cases. Implementation only; CI pending.
- Render PostgreSQL logs at 17:07 UTC confirm authenticated TLS 1.3 session and normal disconnection after 3.007 seconds, not hosted recovery. Manual export remains pending; https://render.com/docs/postgresql-backups . Verified count remains 22/30. No provider calls, charges, network changes or production deployment.


## JSON regression CI evidence — 2026-12-21 16:07 Chile

- Revision `e3ae738cb145aa2158a9af85d3e0bd403c67b8d7`: [Accounts run 567](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50854103935) and [Private transport run 500](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50854104115) both completed successfully. Individual test logs not inspected in this run.
- Render sandbox PostgreSQL logs at 19:07:00–19:07:03 UTC confirm authenticated TLS 1.3 AES-256-GCM connection and 3.007-second session. No archive or restore evidenced.
- Verified count remains 22/30; no task closed. No provider calls, production changes, network changes or infrastructure purchases.

## Duplicate JSON key hardening — 2026-12-21 19:07 Chile

- Functional commit 571d9e6c2d2b7d5ccdffa8cc11dd325165c7017e rejects duplicate JSON object keys at every nesting level. Regression commit 2eb4c18ef16059147e1469da20c202d6f08f54f1 covers conflicting root status, nested payment IDs and valid response. CI status at inspection: []. No local execution claimed.
- Render sandbox logs at 22:07:00–22:07:03 UTC show authenticated TLS 1.3 connection and 3.096-second session; no backup evidence.
- SDK release notes https://github.com/mercadopago/sdk-python/releases report case preservation in 3.3.0 and timestamp tolerance unit fix in 3.4.0. Compare pinned SDK behavior with ESTOA before changing signature acceptance; no fallback added.
- Verified count remains 22/30; no charges, production changes or infrastructure purchases.

## Provider JSON boundary and CI — 2026-12-21 20:07 Chile

- Revision 2eb4c18ef16059147e1469da20c202d6f08f54f1: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50910746239/job/157154497382) and [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50910745244/job/157154492333) completed successfully; job metadata confirms unittest discovery, disposable restore and transport steps. Individual test logs not inspected.
- Functional commit d1ed24f52f994bbfc4b424ef642099e0752ee8b6 rejects exponent overflow to nonfinite floats and sanitizes excessive nesting errors. Regression commit 82bfb066a80fe07d698c49063ff5d0a9836d5629 covers positive/negative overflow, deep nesting and valid exponent notation. Implementation only; CI pending.
- Render sandbox logs at 23:06:59–23:07:02 UTC confirm authenticated TLS 1.3 AES-256-GCM session lasting 3.107 seconds, not backup evidence.
- SDK release notes https://github.com/mercadopago/sdk-python/releases reconfirm timestamp and case handling fixes; no signature acceptance changes. Verified count remains 22/30; no task closed, provider calls, charges, production changes, network changes or infrastructure purchases.


## CI regression correction — 2026-12-21 21:07 Chile

- Accounts run 50921682134 [job logs](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50921682134/job/157191710614): 157 tests, one failure in excessive nesting (4012 bytes); restore step skipped. Private transport run 50921682104 succeeded. Current account CI is not green.
- Commit 3ebf701dad429867d5827649c79b576d479eb001 enforces explicit iterative JSON container depth limit of 64, independent of interpreter recursion limits. Commit c6568606e1c35cc712b92b0036cab1cb38f276ac adds boundary and quoted-bracket tests. New CI not yet verified.
- Render sandbox logs at 2026-12-22 00:07 UTC confirm authenticated TLS 1.3 AES-256-GCM session (3.096 seconds); no dump or restore evidenced. No new task closed; historical verified count 22/30. No provider calls, production changes, network changes or paid infrastructure.


## Corrective CI verification — 2026-12-21 22:07 Chile

- Revision `c6568606e1c35cc712b92b0036cab1cb38f276ac`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50931925483/job/157226182031) logs confirm 157 tests passed before and 129 after disposable restore; excessive nesting regression passed in both suites, pg_restore --exit-on-error and database_ready assertion recorded. [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50931925259) completed successfully. This supersedes the prior CI failure.
- Render sandbox logs at 2026-12-22 01:07 UTC confirm authenticated TLS 1.3 AES-256-GCM session lasting 3.100 seconds; no hosted dump or restore evidenced.
- Official SDK release notes https://github.com/mercadopago/sdk-python/releases confirm case and timestamp fixes; no signature algorithm change or external acceptance claimed. Verified count remains 22/30. No production changes, provider calls, charges, network changes or infrastructure purchases.

## Detailed CI evidence — 2026-12-23 07:07 Chile

- Revision d7096770fe0556e198b3e3ae1b9fba046d775d3f: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50941643480/job/157258920945) decoded logs confirm 157 tests passed before and 129 after disposable restore, with pg_restore --exit-on-error and database_ready assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/50941643479/job/157258920873) concluded success. Existing runs, not new executions.
- Render sandbox logs at 10:07 UTC confirm authenticated TLS 1.3 AES-256-GCM session lasting 3.008 seconds; no hosted export or restore evidenced. Free instance manual export requirement confirmed at https://render.com/docs/postgresql-backups .
- Verified count remains 22/30. No functional changes, provider calls, charges, network changes or production deployment.

## CI and recovery evidence — 2026-12-24 05:07 Chile

- Revision `75404647288f88f101120c89a80981c8d7cd0439`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/51305572556/job/158491250186) decoded logs confirm 157 tests passed before and 129 after disposable restore; [Private transport](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/51305572547) completed successfully. Existing executions, not new tests.
- Render sandbox remains available, PostgreSQL 16, free plan, empty external allowlist, expires 2026-12-31T20:41:42Z. Three logs at 08:07 UTC confirm TLS 1.3 AES-256-GCM authenticated session lasting 3.007 seconds; not backup evidence. Manual export requirement: https://render.com/docs/postgresql-backups .
- Verified count remains 22/30. Documentation evidence only; no functional changes, provider calls, charges, network changes or production deployment.

## CI and recovery access evidence — 2026-12-28 15:07 Chile

- [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/51542330946/job/159294003889): decoded logs confirm 157 tests passed before and 129 after disposable restore, including database_ready assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/51542331027/job/159294003759): decoded logs confirm 2 passed, 0 failed. Existing executions dated December 24, not newly executed tests.
- Render sandbox available, PostgreSQL 16, free plan, expires 2026-12-31T20:41:42Z; empty external allowlist. Logs at 18:07 UTC show authenticated TLS 1.3 session lasting 3.006 seconds. Read-only SQL probe rejected before execution due to empty allowlist; no network changes. Manual encrypted export and isolated restore remain pending. https://render.com/docs/postgresql-backups
- Verified count remains 22/30. Documentation evidence only; no functional changes, provider calls, charges or production deployment.

## Detailed CI evidence — 2026-12-28 19:07 Chile

- Revision `ed9a497e069c4e6af2937a77ed1779dee049d18c`: [Accounts job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/52354622487/job/161930751639) decoded logs confirm 157 tests passed before and 129 after disposable restore, including database_ready assertion. [Private transport job](https://github.com/jorgemayorgaisler-code/Estoa-API/actions/runs/52354622495/job/161930751595) confirms 2 passed, 0 failed. Existing runs, not new executions.
- Render sandbox logs at 22:07 UTC confirm authenticated TLS 1.3 AES-256-GCM session lasting 3.012 seconds; not backup or restore evidence. Manual export remains necessary: https://render.com/docs/postgresql-backups .
- Verified count remains 22/30; tasks 21 and 24–30 remain open. No functional changes, provider calls, charges, network changes or production deployment.

## 2027-01-01 — expired sandbox contingency

- Render metadata confirms `estoa-db-sandbox` suspended for billing, free PostgreSQL 16, empty external allowlist, expiration 2026-12-31T20:41:42Z. Estimated deletion 2027-01-14T20:41:42Z per https://render.com/docs/free. No SQL access or archive recovery established.
- Commit `af864f9e9ab80ee5246f399b2c2b824fcd0266a4` documents encrypted archive inventory, isolated restore and synthetic-only rebuild limitations in [recovery procedure](render-sandbox-recovery.md). Documentation only; no new tests executed.
- Existing Accounts run 52354622487 and Private transport run 52354622495 rechecked: completed/success (workflow metadata). No new raw logs inspected. Verified count 22/30; tasks 21 and 24–30 remain open. No provider calls, charges, infrastructure changes or production deployment.
