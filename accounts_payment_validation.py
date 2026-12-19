from decimal import Decimal, InvalidOperation

def validate_payment_identity(payment, expected_id, expected_amount, expected_merchant):
    """Conservative evidence check; not sufficient to grant access."""
    if not expected_merchant or str(payment.get("id"))!=str(expected_id) or str(payment.get("collector_id"))!=str(expected_merchant):
        raise ValueError("Payment identity mismatch")
    if payment.get("currency_id")!="CLP":
        raise ValueError("Payment currency mismatch")
    try:
        amount=Decimal(str(payment.get("transaction_amount")))
        refunded=Decimal(str(payment.get("transaction_amount_refunded")))
        if not amount.is_finite() or not refunded.is_finite() or amount!=Decimal(expected_amount) or not 0 <= refunded <= amount:
            raise ValueError("Payment amount or refund mismatch")
    except InvalidOperation as exc:
        raise ValueError("Invalid amount") from exc
    return refunded

def validate_payment(payment, expected_id, expected_amount, expected_merchant):
    refunded = validate_payment_identity(payment, expected_id, expected_amount, expected_merchant)
    if payment.get("status") != "approved" or refunded:
        raise ValueError("Payment not approved or refunded")
    return True
