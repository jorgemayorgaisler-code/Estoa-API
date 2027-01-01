import unittest
from unittest.mock import patch
from accounts_payments import create_pending_subscription, provider_request

class PaymentTests(unittest.TestCase):
    @patch("accounts_payments.provider_request")
    @patch.dict("os.environ",{"ESTOA_MP_BACK_URL":"https://example.test/return"})
    def test_price(self, request):
        create_pending_subscription("account-test","payer@example.test")
        path,payload=request.call_args.args
        self.assertEqual(path,"/preapproval")
        self.assertEqual(payload["auto_recurring"]["transaction_amount"],990)
        self.assertEqual(payload["auto_recurring"]["currency_id"],"CLP")
        self.assertEqual(payload["status"],"pending")

    @patch.dict("os.environ",{"ESTOA_MP_MODE":"production","ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"})
    def test_production_blocked(self):
        with self.assertRaises(RuntimeError):
            provider_request("/preapproval")

    @patch.dict("os.environ",{"ESTOA_MP_MODE":"sandbox","ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"})
    @patch("accounts_payments.build_opener")
    def test_response_validation(self, opener):
        response=opener.return_value.open.return_value.__enter__.return_value
        for raw in (b"[]",b"x"*1048577):
            response.read.return_value=raw
            with self.assertRaises(ValueError):
                provider_request("/preapproval")
        response.read.return_value=b'{"id":"test"}'
        self.assertEqual(provider_request("/preapproval"),{"id":"test"})

    def test_redirect_rejected(self):
        from accounts_payments import NoRedirect
        from urllib.request import Request
        from urllib.error import HTTPError
        with self.assertRaises(HTTPError):
            NoRedirect().redirect_request(Request("https://api.mercadopago.com/preapproval"),None,302,"redirect",{}, "https://example.test")

    @patch.dict("os.environ",{"ESTOA_MP_BACK_URL":"https://user:password@example.test"})
    def test_return_url_credentials_rejected(self):
        with self.assertRaises(RuntimeError):
            create_pending_subscription("account-test","payer@example.test")

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox","ESTOA_MP_TEST_ACCESS_TOKEN":"APP_USR-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_unverified_seller_cannot_create_subscription(self, opener):
        response=opener.return_value.open.return_value.__enter__.return_value
        for raw in (b'{"id":3753384627,"tags":[]}', b'{"id":1,"tags":["test_user"]}'):
            opener.reset_mock()
            response.read.return_value=raw
            with self.assertRaises(RuntimeError):
                provider_request("/preapproval", {"status":"pending"})
            self.assertEqual(opener.return_value.open.call_count,1)
            req=opener.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url,"https://api.mercadopago.com/users/me")
            self.assertEqual(req.get_method(),"GET")

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox","ESTOA_MP_TEST_ACCESS_TOKEN":"APP_USR-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_malformed_seller_identity_fails_closed(self, opener):
        response=opener.return_value.open.return_value.__enter__.return_value
        for raw in (b'[]', b'null', b'{', b'{"id":3753384627,"tags":"test_user"}',
                    b'{"id":3753384627,"tags":null}', b'x'*1048577):
            with self.subTest(raw=raw[:80]):
                opener.reset_mock()
                response.read.return_value=raw
                with self.assertRaises(RuntimeError):
                    provider_request("/preapproval", {"status":"pending"})
                self.assertEqual(opener.return_value.open.call_count,1)
                self.assertEqual(opener.return_value.open.call_args.args[0].get_method(),"GET")

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox","ESTOA_MP_TEST_ACCESS_TOKEN":"APP_USR-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_verified_seller_allows_pending_subscription(self, opener):
        import json
        from unittest.mock import MagicMock
        identity, subscription = MagicMock(), MagicMock()
        identity.__enter__.return_value.read.return_value = b'{"id":3753384627,"tags":["test_user"]}'
        subscription.__enter__.return_value.read.return_value = b'{"id":"sandbox-subscription","status":"pending"}'
        opener.return_value.open.side_effect = [identity, subscription]
        with patch.dict("os.environ", {"ESTOA_MP_BACK_URL":"https://example.test/return"}):
            result = create_pending_subscription("account-test", "payer@example.test")
        self.assertEqual(result["status"], "pending")
        calls = opener.return_value.open.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0].args[0].full_url, "https://api.mercadopago.com/users/me")
        req = calls[1].args[0]
        self.assertEqual(req.full_url, "https://api.mercadopago.com/preapproval")
        self.assertEqual(req.get_method(), "POST")
        payload = json.loads(req.data)
        self.assertEqual(payload["external_reference"], "account-test")
        self.assertEqual(payload["auto_recurring"], {"frequency":1,"frequency_type":"months","transaction_amount":990,"currency_id":"CLP"})
        self.assertEqual(payload["status"], "pending")
        self.assertNotIn("card_token_id", payload)

    @patch.dict("os.environ", {"ESTOA_MP_MODE": "sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN": "TEST-example"})
    @patch("accounts_payments.build_opener")
    def test_errors_do_not_retain_provider_response(self, opener):
        from io import BytesIO
        from urllib.error import HTTPError

        body = BytesIO(b"private provider diagnostic")
        opener.return_value.open.side_effect = HTTPError(
            "https://api.mercadopago.com/v1/payments/12345", 400, "private error", {}, body,
        )
        with self.assertRaises(HTTPError) as caught:
            provider_request("/v1/payments/12345")
        self.assertEqual(caught.exception.code, 400)
        self.assertNotIn("private", str(caught.exception))
        self.assertNotIn("12345", caught.exception.url)
        self.assertTrue(body.closed)

    @patch("accounts_payments.build_opener")
    def test_unexpected_endpoint_is_rejected_before_sending_credentials(self, opener):
        for path in ("//example.test", "/users/me?unexpected=value", "/preapproval/../users", "/users/\nme"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                provider_request(path)
        opener.assert_not_called()

    @patch("accounts_payments.provider_request")
    @patch.dict("os.environ", {"ESTOA_MP_BACK_URL":"https://example.test/return"}, clear=True)
    def test_pending_contract_has_no_payment_method_or_provider_trial(self, request):
        create_pending_subscription("account-test", "payer@example.test")
        path, payload = request.call_args.args
        self.assertEqual(path, "/preapproval")
        self.assertEqual(payload["payer_email"], "payer@example.test")
        self.assertEqual(payload["back_url"], "https://example.test/return")
        self.assertEqual(payload["status"], "pending")
        for field in ("card_token_id", "account_money", "preapproval_plan_id"):
            self.assertNotIn(field, payload)
        self.assertNotIn("free_trial", payload["auto_recurring"])

    @patch("accounts_payments.provider_request")
    @patch.dict("os.environ", {"ESTOA_MP_BACK_URL":"https://example.test/return", "ESTOA_SANDBOX_BUYER_EMAIL":"buyer@example.test", "ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"APP_USR-example"}, clear=True)
    def test_invalid_sandbox_buyer_override_never_calls_provider(self, request):
        with self.assertRaises(RuntimeError):
            create_pending_subscription("account-test", "payer@example.test")
        request.assert_not_called()

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_mutating_authoritative_read_endpoints_is_rejected(self, opener):
        for path in ("/users/me", "/preapproval/subscription-test",
                     "/authorized_payments/123", "/v1/payments/123",
                     "/preapproval/search"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                provider_request(path, {"status":"authorized"})
        opener.assert_not_called()

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_authoritative_resource_helpers_use_get_and_reject_path_injection(self, opener):
        from accounts_payments import fetch_subscription, fetch_authorized_payment, fetch_payment
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = b'{"id":"fixture"}'
        for helper, identifier, expected in (
            (fetch_subscription, "sub-test", "/preapproval/sub-test"),
            (fetch_authorized_payment, 123, "/authorized_payments/123"),
            (fetch_payment, 456, "/v1/payments/456"),
        ):
            with self.subTest(path=expected):
                opener.reset_mock()
                self.assertEqual(helper(identifier), {"id":"fixture"})
                req = opener.return_value.open.call_args.args[0]
                self.assertEqual(req.full_url, "https://api.mercadopago.com" + expected)
                self.assertEqual(req.get_method(), "GET")
                self.assertIsNone(req.data)
                opener.reset_mock()
                with self.assertRaises(ValueError):
                    helper("../users/me")
                opener.assert_not_called()

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"APP_USR-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_authoritative_reads_require_verified_app_usr_seller(self, opener):
        from accounts_payments import fetch_subscription, fetch_authorized_payment, fetch_payment
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = b'{"id":1,"tags":["test_user"]}'
        for helper, identifier in ((fetch_subscription, "sub-test"), (fetch_authorized_payment, 123), (fetch_payment, 456)):
            with self.subTest(helper=helper.__name__):
                opener.reset_mock()
                with self.assertRaises(RuntimeError):
                    helper(identifier)
                self.assertEqual(opener.return_value.open.call_count, 1)
                req = opener.return_value.open.call_args.args[0]
                self.assertEqual(req.full_url, "https://api.mercadopago.com/users/me")
                self.assertEqual(req.get_method(), "GET")

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_provider_response_size_boundary_and_invalid_encoding(self, opener):
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = b'{}' + b' ' * (1048576 - 2)
        self.assertEqual(provider_request("/v1/payments/123"), {})
        response.read.assert_called_with(1048577)
        for raw in (b'{}' + b' ' * (1048577 - 2), b'\xff', b'null', b'123'):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                response.read.return_value = raw
                provider_request("/v1/payments/123")

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_provider_search_query_is_read_only(self, opener):
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = b'{"results":[]}'
        path = "/preapproval/search?limit=10&offset=0"
        self.assertEqual(provider_request(path), {"results":[]})
        req = opener.return_value.open.call_args.args[0]
        self.assertEqual(req.full_url, "https://api.mercadopago.com" + path)
        self.assertEqual(req.get_method(), "GET")
        self.assertIsNone(req.data)
        opener.reset_mock()
        for invalid in (path + "#fragment", "/preapproval/sub-test?limit=10",
                        "/v1/payments/123?limit=10"):
            with self.subTest(path=invalid), self.assertRaises(ValueError):
                provider_request(invalid)
        opener.assert_not_called()

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_provider_search_preserves_encoded_filters(self, opener):
        from urllib.parse import urlencode
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = b'{"paging":{"offset":0,"limit":20,"total":0},"results":[]}'
        query = urlencode({"payer_email":"buyer+fixture@example.test",
                           "status":"pending,authorized","sort":"payer_id:asc",
                           "offset":0,"limit":20})
        path = "/preapproval/search?" + query
        result = provider_request(path)
        self.assertEqual(result["paging"]["total"], 0)
        self.assertEqual(result["results"], [])
        req = opener.return_value.open.call_args.args[0]
        self.assertEqual(req.full_url, "https://api.mercadopago.com" + path)
        self.assertEqual(req.get_method(), "GET")
        self.assertIsNone(req.data)
        self.assertEqual(opener.return_value.open.call_count, 1)

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"APP_USR-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_subscription_search_requires_verified_seller(self, opener):
        from unittest.mock import MagicMock
        identity, search = MagicMock(), MagicMock()
        identity.__enter__.return_value.read.return_value = b'{"id":1,"tags":["test_user"]}'
        opener.return_value.open.return_value = identity
        path = "/preapproval/search?status=pending&limit=20"
        with self.assertRaises(RuntimeError):
            provider_request(path)
        self.assertEqual(opener.return_value.open.call_count, 1)
        self.assertEqual(opener.return_value.open.call_args.args[0].full_url,
                         "https://api.mercadopago.com/users/me")
        opener.reset_mock()
        identity.__enter__.return_value.read.return_value = b'{"id":3753384627,"tags":["test_user"]}'
        search.__enter__.return_value.read.return_value = b'{"results":[]}'
        opener.return_value.open.side_effect = [identity, search]
        self.assertEqual(provider_request(path), {"results":[]})
        calls = opener.return_value.open.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1].args[0].full_url, "https://api.mercadopago.com" + path)
        for call in calls:
            self.assertEqual(call.args[0].get_method(), "GET")
            self.assertIsNone(call.args[0].data)

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_provider_disables_environment_proxies_and_redirects(self, opener):
        from accounts_payments import NoRedirect
        from urllib.request import ProxyHandler
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = b'{"id":"fixture"}'
        with patch.dict("os.environ", {"HTTPS_PROXY":"https://proxy.example.test:8443"}):
            self.assertEqual(provider_request("/v1/payments/123"), {"id":"fixture"})
        proxy, redirect = opener.call_args.args
        self.assertIsInstance(proxy, ProxyHandler)
        self.assertEqual(proxy.proxies, {})
        self.assertIsInstance(redirect, NoRedirect)
        self.assertEqual(opener.return_value.open.call_args.kwargs["timeout"], 15)

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_provider_redirect_error_is_sanitized(self, opener):
        from io import BytesIO
        from urllib.error import HTTPError
        body = BytesIO(b"private redirect diagnostic")
        opener.return_value.open.side_effect = HTTPError(
            "https://api.mercadopago.com/v1/payments/123", 302,
            "private redirect", {"Location":"https://example.test/private"}, body)
        with self.assertRaises(HTTPError) as caught:
            provider_request("/v1/payments/123")
        self.assertEqual(caught.exception.code, 302)
        self.assertEqual(caught.exception.url, "https://api.mercadopago.com")
        self.assertNotIn("private", str(caught.exception))
        self.assertTrue(body.closed)
        self.assertEqual(opener.return_value.open.call_count, 1)

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"APP_USR-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_seller_http_failure_prevents_checkout(self, opener):
        from io import BytesIO
        from urllib.error import HTTPError
        for status in (401, 403, 429, 503):
            with self.subTest(status=status):
                opener.reset_mock()
                body = BytesIO(b"private seller diagnostic")
                opener.return_value.open.side_effect = HTTPError(
                    "https://api.mercadopago.com/users/me", status,
                    "private seller diagnostic", {}, body)
                with self.assertRaises(HTTPError) as caught:
                    provider_request("/preapproval", {"status":"pending"})
                self.assertEqual(caught.exception.code, status)
                self.assertEqual(caught.exception.url, "https://api.mercadopago.com")
                self.assertNotIn("private", str(caught.exception))
                self.assertTrue(body.closed)
                self.assertEqual(opener.return_value.open.call_count, 1)
                req = opener.return_value.open.call_args.args[0]
                self.assertEqual(req.full_url, "https://api.mercadopago.com/users/me")
                self.assertEqual(req.get_method(), "GET")
                self.assertIsNone(req.data)

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_nonfinite_provider_json_rejected(self, opener):
        response = opener.return_value.open.return_value.__enter__.return_value
        for raw in (b'{"amount":NaN}', b'{"amount":Infinity}', b'{"amount":-Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                response.read.return_value = raw
                provider_request("/v1/payments/123")

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_provider_rejects_duplicate_json_keys(self, opener):
        response = opener.return_value.open.return_value.__enter__.return_value
        for raw in (b'{"status":"rejected","status":"approved"}',
                    b'{"payment":{"id":1,"id":2}}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                response.read.return_value = raw
                provider_request("/v1/payments/123")
        response.read.return_value = b'{"status":"approved","payment":{"id":1}}'
        self.assertEqual(provider_request("/v1/payments/123")["payment"]["id"], 1)

    @patch.dict("os.environ", {"ESTOA_MP_MODE":"sandbox", "ESTOA_MP_TEST_ACCESS_TOKEN":"TEST-example"}, clear=True)
    @patch("accounts_payments.build_opener")
    def test_provider_rejects_float_overflow_and_excessive_nesting(self, opener):
        response = opener.return_value.open.return_value.__enter__.return_value
        for raw in (b'{"amount":1e999}', b'{"amount":-1e999}',
                    b'{"nested":' + b'[' * 2000 + b'0' + b']' * 2000 + b'}'):
            with self.subTest(size=len(raw)), self.assertRaisesRegex(ValueError, "Invalid provider response"):
                response.read.return_value = raw
                provider_request("/v1/payments/123")
        # Root object counts as depth one; quoted brackets are not containers.
        response.read.return_value = b'{"nested":' + b'[' * 63 + b'0' + b']' * 63 + b'}'
        self.assertIn("nested", provider_request("/v1/payments/123"))
        response.read.return_value = b'{"nested":' + b'[' * 64 + b'0' + b']' * 64 + b'}'
        with self.assertRaisesRegex(ValueError, "Invalid provider response"):
            provider_request("/v1/payments/123")
        response.read.return_value = b'{"text":"' + b'[' * 100 + b'"}'
        self.assertEqual(provider_request("/v1/payments/123")["text"], "[" * 100)
        response.read.return_value = b'{"amount":9.9e2}'
        self.assertEqual(provider_request("/v1/payments/123")["amount"], 990)
