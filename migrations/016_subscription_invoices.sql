BEGIN;
ALTER TABLE subscription_payments DROP CONSTRAINT subscription_payments_status_check;
ALTER TABLE subscription_payments ADD CHECK (status IN ('approved','refunded','charged_back','unconfirmed'));
CREATE TABLE subscription_invoices (
 provider_invoice_id text PRIMARY KEY,
 provider_id text NOT NULL REFERENCES subscriptions(provider_id),
 provider_payment_id text NOT NULL UNIQUE,
 debit_at timestamptz NOT NULL,
 payment_status text NOT NULL CHECK (payment_status IN ('approved','rejected','pending','in_process','cancelled','refunded','charged_back')),
 verified_at timestamptz NOT NULL DEFAULT now()
);
COMMIT;
