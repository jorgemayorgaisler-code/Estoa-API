# Mercado Pago notification contract

## Temporary hosted sandbox diagnostic — 2026-12-14

Render recorded `HMAC mismatch` and HTTP 401 at 12:39:39 UTC (09:39:39 in Santiago). The active API deploy `dep-dc8n7a7f3r2c73fdvfig` still points to `12222c3`. The live rejection confirms a nonempty runtime secret and structurally valid signed input within the freshness window. The historical log cannot establish key equality or recover the original signed headers.

### Prepare the sandbox rollout

1. Target only Render service `srv-dc7j1hmtlv9c738h5k0g` (`estoa-api-sandbox`). Record the deployed revision and confirm the candidate's database schema requirements against sandbox. In particular, newer revisions expect migration 016 for readiness. If the schema is behind, stop before deploying that revision. Review the start command and keep the one-off sandbox reconcile, trial expiry and payment probe flags off for the diagnostic rollout.
2. Deploy a reviewed revision containing this diagnostic only after the sandbox preflight passes. Leave the existing signing secret in place for the comparison. Set `ESTOA_MP_WEBHOOK_DIAGNOSTIC_UNTIL` to a ten-digit Unix timestamp in **seconds**, 15–30 minutes ahead of the planned request. Enable against the existing sandbox webhook only. The code requires the exact Render service ID, sandbox mode, the webhook preview flag and a deadline within 1,800 seconds. It expires automatically. Keep debug request or header dumps disabled.
3. Confirm the live revision and `GET /ready`. Send one simulator notification for the existing sandbox resource and correlate its time and HTTP response with `Sandbox webhook diagnostic`. This is a notification test, with no checkout or new payment. Fields describe header/query multiplicity, format, lowercasing, timestamp units and freshness, whether the secret is set and whether it has outer whitespace, and the match outcome. They omit the manifest, identifiers, timestamps from the request, raw headers, signatures and secret-derived fingerprints.
4. If there is another HMAC mismatch with well-formed input, compare the provider-side delivery inputs and effective Render secret privately. Presence and whitespace checks cannot prove key equality. Never trim or substitute secret bytes to make an invalid request pass. Remove the diagnostic setting after collecting the result. Keep invalid signatures at HTTP 401 and confirm that the diagnostic stops logging once expired.

The signed manifest remains `id:<lowercase query data.id>;request-id:<original x-request-id>;ts:<original ts>;`. Neither the event topic nor fields in the JSON body participate. Timestamp conversion applies only to the freshness check. [Mercado Pago HMAC manifest](https://www.mercadopago.com.ar/developers/en/docs/checkout-api-orders/optional-notifications) · [Mercado Pago Data ID normalization](https://www.mercadopago.cl/developers/en/docs/wallet-connect/notifications) · [Render service identity](https://render.com/docs/environment-variables#render_service_id).

## Sandbox simulator diagnostics — 2026-12-03

Render recorded `HMAC mismatch` at 18:25:58, 18:27:56 and 18:28:08 UTC. This branch of the deployed validator requires a configured secret, valid query ID and request ID, a parseable signature and a timestamp within the allowed window. It only runs after calculating HMAC-SHA256 over the canonical manifest. The logs do not establish which application signed the delivery or whether its signing key matches the sandbox setting.

Use the **Webhook signing secret** from the exact Mercado Pago Developers application used by the simulator in the Render service `estoa-api-sandbox` variable `ESTOA_MP_WEBHOOK_SECRET`. Preserve the key bytes and keep the value in the secret settings. After verifying the configuration, rerun the simulator using `subscription_preapproval` and the existing sandbox subscription ID. Check for HTTP 200 and inbox acceptance. This test uses the existing subscription and does not start a checkout.

The manifest preserves the original request ID and timestamp text and lowercases the query `data.id`. Seconds and milliseconds are interpreted only for the five-minute freshness check. The receiver rejects duplicate signed headers and does not accept body IDs for signature validation. [Mercado Pago signature reference](https://www.mercadopago.cl/developers/es/docs/wallet-connect/notifications).

### Simulator retry after secret update

At 18:59:59 UTC Render recorded `HMAC mismatch` and HTTP 401. Its access log showed the verified subscription ID in query `data.id` and `type=subscription_authorized_payment`. The simulator body reported `subscription_preapproval`. The live deployment was still revision `12222c3`. The secret update restarted that revision.

The sandbox simulator was open in the application ending in `0851`. Its displayed sample body claims an application ending in `1928` and contains a fixed 2021 date and notification ID `123456`. This establishes a mismatch between the selected application and the displayed body. It does not establish that the sample's application signed the HTTP request. The sandbox signing value stayed masked during inspection.

Neither query `type` nor body fields are inputs to the HMAC. In particular, `application_id` from a failed delivery is a claim, not proof of the signer. A signed regression fixture reproduces the topic mismatch while preserving the signed tuple and succeeds. Replacing the query resource with the invoice ID while keeping the original signature fails. Dispatch must identify the resource through authoritative provider data before making any billing changes.

The regression fixture passed with both the current checkout of the receiver and the receiver and HMAC code from the live revision `12222c3`. There is no evidence that deploying a different receiver revision would resolve this delivery.

To distinguish a signing-key mismatch from changed signed inputs, correlate the simulator delivery under its application with the sandbox receipt. Review only the non-secret application ID and timestamp in shared evidence. If the provider exposes the original headers, compare the two HMAC computations privately using the signing secret from that application's Webhook panel, then the effective Render value, and the exact delivered query ID, request ID and timestamp. Record only the match results. A configured variable and a successful restart do not establish that the signing secrets match. [Mercado Pago SDK verification inputs](https://www.mercadopago.com.ar/developers/en/docs/checkout-api-orders/optional-notifications).
Reviewed 2026-11-26:
https://www.mercadopago.cl/developers/es/docs/subscriptions/additional-content/your-integrations/notifications/webhooks
https://www.mercadopago.cl/developers/es/docs/subscriptions/additional-content/your-integrations/notifications/additional-info
https://www.mercadopago.cl/developers/es/docs/checkout-api-orders/optional-notifications

Verify x-signature, x-request-id and query data.id using HMAC SHA256. Require complete signed tuple in ESTOA preview; test actual provider retries against timestamp tolerance.
Handle subscription_preapproval, subscription_authorized_payment and payment separately. Fetch authoritative subscription, invoice (/authorized_payments/{id}) and payment (/v1/payments/{id}) before entitlement changes.
Persist authenticated notifications before acknowledging HTTP 200/201 within 22 seconds. A durable worker must retry failed processing; duplicate notifications must not duplicate subscription or paid period.
Do not infer paid period from receipt time or subscription authorization. Confirm invoice-to-payment linkage, account, currency, amount, merchant, refunded amounts and authoritative billing period using sandbox fixtures. Cancellation and partial-refund policy remains a release gate.
No webhook exposure or real charge until sandbox acceptance and deployment approval.

## Official documentation review 2026-11-30
https://www.mercadopago.cl/developers/es/reference/online-payments/subscriptions/overview
https://www.mercadopago.cl/developers/es/docs/subscriptions/integration-configuration/subscription-no-associated-plan/pending-payments
https://www.mercadopago.cl/developers/es/docs/subscriptions/subscription-management

Confirmed POST /preapproval with pending status and GET /preapproval/{id}, GET /authorized_payments/{id}, GET /v1/payments/{id}. Provider cancellation spelling is canceled; normalize to internal cancelled. This does not resolve paid-through cancellation policy. Official notification documentation confirms 200/201 acknowledgement within 22 seconds and retry delivery. Task 25 remains open pending authoritative response field and billing boundary verification; no sandbox request made. ESTOA trial remains separate from provider billing.

## Commercial trial boundary 2026-12-01

Mercado Pago documents pending subscriptions as buyer-initiated checkout and
authorized subscriptions as recurring billing. ESTOA starts the free month in its own
database. During an active trial the backend rejects checkout before reserving anything.
Expiry creates no subscription. Paid checkout at CLP 990 per month requires a separate
request with explicit consent. The exact response fields and webhook behavior still
require a sandbox merchant and buyer.

- [Pending subscriptions](https://www.mercadopago.cl/developers/es/docs/subscriptions/integration-configuration/subscription-no-associated-plan/pending-payments)
- [Authorized payments](https://www.mercadopago.cl/developers/es/docs/subscriptions/integration-configuration/subscription-no-associated-plan/authorized-payments)
