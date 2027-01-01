DO $$
BEGIN
 IF NOT EXISTS (
     SELECT 1 FROM accounts a
     JOIN free_station_entitlements f ON f.account_id=a.id
     JOIN account_admin_grants g ON g.account_id=a.id
     JOIN subscriptions s ON s.account_id=a.id
     JOIN subscription_payments p ON p.provider_id=s.provider_id
     JOIN subscription_invoices i ON i.provider_id=s.provider_id AND i.provider_payment_id=p.provider_payment_id
     WHERE a.id='9b0666a7-a404-4f82-93db-a2d506aeaa27'
       AND a.email='restore-probe@example.test' AND a.email_verified_at IS NOT NULL
       AND f.station_id='CUR001' AND g.revoked_at IS NOT NULL
       AND s.provider_id='restore-probe' AND s.status='authorized' AND s.amount_clp=990 AND s.access_until IS NULL
       AND p.provider_payment_id='restore-payment' AND p.amount_clp=990 AND p.currency='CLP' AND p.status='refunded'
       AND i.provider_invoice_id='restore-invoice' AND i.payment_status='refunded' AND i.debit_at=p.period_start
 ) THEN
     RAISE EXCEPTION 'Restore fixture failed integrity or entitlement checks';
 END IF;
END;
$$;
