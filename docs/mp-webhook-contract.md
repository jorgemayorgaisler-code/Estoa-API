# Mercado Pago notification contract

## Sandbox simulator diagnostics — 2026-12-03

Render recorded `HMAC mismatch` at 18:25:58, 18:27:56 and 18:28:08 UTC. This branch of the deployed validator requires a configured secret, valid query ID and request ID, a parseable signature and a timestamp within the allowed window. It only runs after calculating HMAC-SHA256 over the canonical manifest. The logs do not establish which application signed the delivery or whether its signing key matches the sandbox setting.

Use the **Webhook signing secret** from the exact Mercado Pago Developers application used by the simulator in the Render service `estoa-api-sandbox` variable `ESTOA_MP_WEBHOOK_SECRET`. Preserve the key bytes and keep the value in the secret settings. After verifying the configuration, rerun the simulator using `subscription_preapproval` and the existing sandbox subscription ID. Check for HTTP 200 and inbox acceptance. This test uses the existing subscription and does not start a checkout.

The manifest preserves the original request ID and timestamp text and lowercases the query `data.id`. Seconds and milliseconds are interpreted only for the five-minute freshness check. The receiver rejects duplicate signed headers and does not accept body IDs for signature validation. [Mercado Pago signature reference](https://www.mercadopago.cl/developers/es/docs/wallet-connect/notifications).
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
