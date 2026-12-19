import unittest
from accounts_payment_validation import validate_payment
class PaymentEvidenceTests(unittest.TestCase):
    def test_evidence(self):
        p=dict(id=123,collector_id=456,currency_id="CLP",status="approved",transaction_amount=990,transaction_amount_refunded=0)
        self.assertTrue(validate_payment(p,123,990,456))
        for changes in [dict(status="pending"),dict(currency_id="USD"),dict(transaction_amount=2990),dict(transaction_amount_refunded=1),dict(collector_id=789),dict(transaction_amount_refunded=None)]:
            with self.assertRaises(ValueError):
                validate_payment(dict(p,**changes),123,990,456)

    def test_rejects_invalid_authoritative_evidence(self):
        payment = dict(id=123, collector_id=456, currency_id="CLP",
                       status="approved", transaction_amount=990,
                       transaction_amount_refunded=0)
        for changes in (
            dict(id=124), dict(id=None), dict(status="rejected"),
            dict(transaction_amount="NaN"), dict(transaction_amount="Infinity"),
            dict(transaction_amount_refunded="NaN"),
            dict(transaction_amount_refunded="-Infinity"),
            dict(transaction_amount_refunded=-1),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_payment(dict(payment, **changes), 123, 990, 456)
        for merchant in (None, "", 0):
            with self.subTest(merchant=merchant), self.assertRaises(ValueError):
                validate_payment(payment, 123, 990, merchant)
