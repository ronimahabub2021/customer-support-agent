import unittest
from unittest.mock import patch

from app.core import model_router


class FakeResponse:
    def __init__(self, text):
        self.text = text


class TestModelRouterAdditional(unittest.TestCase):

    def test_no_models_configured(self):
        with patch.object(model_router, "MODEL_CHAIN", []):
            with self.assertRaisesRegex(RuntimeError, "No Gemini models configured"):
                model_router.generate_response("Hello")

    def test_empty_response_raises_error(self):
        with (
            patch.object(model_router, "MODEL_CHAIN", ["primary"]),
            patch.object(
                model_router.client.models,
                "generate_content",
                return_value=FakeResponse(""),
            ),
            self.assertRaisesRegex(RuntimeError, "returned an empty response"),
        ):
            model_router.generate_response("Hello")

    def test_timeout_error_uses_fallback(self):
        with (
            patch.object(model_router, "MODEL_CHAIN", ["primary", "fallback"]),
            patch.object(
                model_router.client.models,
                "generate_content",
                side_effect=[
                    TimeoutError("Request timed out"),
                    FakeResponse("Fallback response"),
                ],
            ) as mock_generate,
        ):
            result = model_router.generate_response("Hello")

        self.assertEqual(result, "Fallback response")
        self.assertEqual(mock_generate.call_count, 2)

    def test_connection_error_uses_fallback(self):
        with (
            patch.object(model_router, "MODEL_CHAIN", ["primary", "fallback"]),
            patch.object(
                model_router.client.models,
                "generate_content",
                side_effect=[
                    ConnectionError("Network unavailable"),
                    FakeResponse("Fallback response"),
                ],
            ) as mock_generate,
        ):
            result = model_router.generate_response("Hello")

        self.assertEqual(result, "Fallback response")
        self.assertEqual(mock_generate.call_count, 2)

    def test_should_try_next_model_for_retryable_status_codes(self):
        class StatusError(Exception):
            def __init__(self, status_code):
                self.status_code = status_code

        retryable_codes = [404, 408, 409, 429, 500, 502, 503, 504]

        for code in retryable_codes:
            with self.subTest(status_code=code):
                self.assertTrue(
                    model_router.should_try_next_model(StatusError(code))
                )

    def test_should_not_retry_non_retryable_status_code(self):
        class StatusError(Exception):
            status_code = 401

        self.assertFalse(
            model_router.should_try_next_model(StatusError())
        )

    def test_should_not_retry_unknown_exception(self):
        self.assertFalse(
            model_router.should_try_next_model(ValueError("Invalid input"))
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
