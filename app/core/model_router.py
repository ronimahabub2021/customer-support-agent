import logging
import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Gemini API client
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY is missing from .env")

client = genai.Client(api_key=api_key)

# Model configuration
PRIMARY_MODEL = os.getenv("GEMINI_PRIMARY_MODEL")

FALLBACK_MODELS = [
    model.strip()
    for model in os.getenv("GEMINI_FALLBACK_MODELS", "").split(",")
    if model.strip()
]

MODEL_CHAIN = [model for model in [PRIMARY_MODEL, *FALLBACK_MODELS] if model]

# Temporary errors where trying another model may help
RETRYABLE_STATUS_CODES = {404, 408, 409, 429, 500, 502, 503, 504}


def should_try_next_model(error):
    """Determine whether another model should be attempted."""

    status_code = getattr(error, "status_code", None)

    if status_code is not None:
        return status_code in RETRYABLE_STATUS_CODES

    # Network/timeout exceptions may not have an HTTP status code.
    return isinstance(error, (TimeoutError, ConnectionError))


def generate_response(prompt: str) -> str:
    """Try primary model, then fallback models."""

    if not MODEL_CHAIN:
        raise RuntimeError("No Gemini models configured.")

    errors = []

    for index, model in enumerate(MODEL_CHAIN):
        role = "PRIMARY" if index == 0 else f"FALLBACK {index}"

        try:
            logger.info("Trying %s model: %s", role, model)

            response = client.models.generate_content(model=model, contents=prompt)

            if not response.text:
                raise RuntimeError(f"{model} returned an empty response")

            logger.info("Successful response from: %s", model)
            return response.text

        except Exception as error:
            logger.exception("Model failed: %s", model)
            errors.append(f"{model}: {error}")

            if not should_try_next_model(error):
                logger.error("Non-retryable error. Stopping fallback.")
                raise

    raise RuntimeError("All configured Gemini models failed:\n" + "\n".join(errors))


if __name__ == "__main__":
    try:
        answer = generate_response(
            "বাংলায় একজন E-commerce Customer Support Agent হিসেবে পরিচয় দাও।"
        )
        print("\nAI Response:\n", answer)

    except Exception as error:
        print("\nAll models failed:", error)
