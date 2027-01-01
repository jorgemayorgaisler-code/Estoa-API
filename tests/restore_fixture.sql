BEGIN;
INSERT INTO accounts(id,email,password_hash,email_verified_at)
VALUES ('9b0666a7-a404-4f82-93db-a2d506aeaa27','restore-probe@example.test','synthetic-fixture',now());
INSERT INTO free_station_entitlements(account_id,station_id)
VALUES ('9b0666a7-a404-4f82-93db-a2d506aeaa27','CUR001');
INSERT INTO account_admin_grants(account_id,revoked_at)
VALUES ('9b0666a7-a404-4f82-93db-a2d506aeaa27',now());
INSERT INTO subscriptions(provider_id,account_id,status,amount_clp)
VALUES ('restore-probe','9b0666a7-a404-4f82-93db-a2d506aeaa27','authorized',990);
INSERT INTO subscription_payments(provider_payment_id,provider_id,amount_clp,currency,period_start,period_end,status)
VALUES ('restore-payment','restore-probe',990,'CLP','2026-12-01T00:00:00Z','2027-01-01T00:00:00Z','refunded');
INSERT INTO subscription_invoices(provider_invoice_id,provider_id,provider_payment_id,debit_at,payment_status)
VALUES ('restore-invoice','restore-probe','restore-payment','2026-12-01T00:00:00Z','refunded');
COMMIT;
