import unittest
from unittest.mock import patch

from app.core import model_router


class FakeError(Exception):
    def __init__(self, status_code):
        super().__init__(f"HTTP {status_code}")
        self.status_code = status_code


class FakeResponse:
    def __init__(self, text):
        self.text = text


class TestModelRouter(unittest.TestCase):
    def test_fallback_when_primary_fails(self):

        with(
            patch.object(model_router, "MODEL_CHAIN", ["primary-model", "fallback-model"]),
            patch.object(
            model_router.client.models,
            "generate_content",
            side_effect=[FakeError(503), FakeResponse("Fallback successful")],
        ) as mock_generate,
        ):
            result = model_router.generate_response("বাংলায় পরিচয় দাও")

        self.assertEqual(result, "Fallback successful")
        self.assertEqual(mock_generate.call_count, 2)

        print("Fallback test passed!")

    def test_primary_success_without_fallback(self):

        with patch.object(
            model_router.client.models,
            "generate_content",
            return_value=FakeResponse("Primary successful"),
        ) as mock_generate:
            result = model_router.generate_response("Hello")

        self.assertEqual(result, "Primary successful")
        self.assertEqual(mock_generate.call_count, 1)

        print("Primary test passed!")

    def test_all_models_fail(self):

        with (
            patch.object(model_router, "MODEL_CHAIN", ["primary-model", "fallback-model"]),
            patch.object(
                model_router.client.models,
                "generate_content",
                side_effect=[
                    FakeError(503),
                    FakeError(503),
                ],
            ) as mock_generate,
            self.assertRaises(RuntimeError),
        ):
            model_router.generate_response("Hello")

        self.assertEqual(mock_generate.call_count, 2)

        print("All models failure test passed!")

    def test_non_retryable_error(self):

        with (
            patch.object(
                model_router.client.models,
                "generate_content",
                side_effect=FakeError(401),
            ) as mock_generate,
            self.assertRaises(FakeError),
        ):
            model_router.generate_response("Hello")

        self.assertEqual(mock_generate.call_count, 1)

        print("Non-retryable error test passed!")


if __name__ == "__main__":
    unittest.main(verbosity=2)
