import pytest

from app.core.rate_limit import limiter


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Start every test with empty rate-limit counters.

    Rate limits are stored in memory per process, so without this the new
    login/register limits would carry over from one test to the next.
    """
    limiter.reset()
    yield
