# Mercado Pago notification contract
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
