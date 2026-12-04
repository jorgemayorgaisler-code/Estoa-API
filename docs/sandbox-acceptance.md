# Sandbox acceptance
Provider endpoint paths and response fields remain provisional until verified against official documentation and actual sandbox responses.
Use isolated PostgreSQL and test credentials. Inject secrets through the preview host's secret settings or the local process environment.
Capture redacted fixtures for subscription, recurring invoice, payment, refund and chargeback. Verify merchant, account linkage, currency, amount, payment identity and authoritative billing boundaries. Never infer a paid period from notification arrival.
Test replay, out-of-order events, duplicate billing periods, expired worker leases, failed requests, future periods and partial refunds. Confirm paid-through cancellation policy and future-period activation before release.
Keep checkout and webhook flags disabled in shared environments until acceptance. This checklist authorizes only test transactions and local resources.

## Local sandbox without hosted infrastructure

1. Sign in to Mercado Pago Developers with the account that owns the integration.
   In **Tus integraciones**, create or select a dedicated test application for
   subscriptions. Open **Credenciales de prueba** and use the application's test
   access token. ESTOA requires a `TEST-` token. If the panel provides a different
   credential format, stop and confirm the provider's test mode before changing
   the guard. When checkout requires separate identities, use **Cuentas de prueba**
   to create a buyer and seller for Chile. Sign in as the buyer in a separate
   browser profile and use only documented test payment details.
2. Use a loopback PostgreSQL database populated with synthetic data and apply the
   migrations before starting the preview. Set `ESTOA_MP_MODE=sandbox`,
   `ESTOA_CHECKOUT_PREVIEW=true`, `ESTOA_MP_TEST_ACCESS_TOKEN` and an isolated HTTPS
   return URL in `ESTOA_MP_BACK_URL` for the local checkout preview. Pass secrets
   through the local process environment and keep them out of logs and Git.
3. For the incoming webhook, start a separate loopback process exposing only
   `POST /payments/webhook`. For example, create a temporary Python module
   `sandbox_webhook.py` in an isolated working copy:

   ```python
   from fastapi import FastAPI
   from accounts_webhook_routes import build_webhook_router

   app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
   app.include_router(build_webhook_router())
   ```

   Run `python -m uvicorn sandbox_webhook:app --host 127.0.0.1 --port 8081` with
   `ESTOA_MP_MODE=sandbox`, `ESTOA_WEBHOOK_PREVIEW=true`,
   `ESTOA_MP_WEBHOOK_SECRET` and the synthetic `ESTOA_DATABASE_URL`. Run
   `cloudflared tunnel --url http://127.0.0.1:8081` to obtain a temporary HTTPS URL
   without a Cloudflare account or domain. Anyone with the URL can reach this
   receiver, and ESTOA verifies the Mercado Pago signature before storing an event.
   Keep the checkout, accounts, admin and navigation processes off this tunnel.
4. In the test application's **Webhooks** configuration, register the tunnel URL
   ending in `/payments/webhook` for test delivery. Use its signing secret in
   `ESTOA_MP_WEBHOOK_SECRET`. Select subscription and authorized-payment events,
   plus payment events where the test configuration offers them. Run the simulator
   and confirm a signed notification is persisted before HTTP 200. Then perform
   a buyer-initiated test checkout and collect redacted provider responses and
   webhook evidence. Stop the tunnel and local processes at the end.

The local receiver tests delivery into the inbox. The automatic provider dispatcher
still requires an end-to-end acceptance run before any entitlement automation.

- [Mercado Pago test accounts](https://www.mercadopago.cl/developers/es/docs/your-integrations/test/accounts)
- [Mercado Pago subscription webhooks](https://www.mercadopago.cl/developers/es/docs/subscriptions/additional-content/your-integrations/notifications/webhooks)
- [Temporary Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)
