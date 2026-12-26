import pytest
from google.adk.models.google_llm import _ResourceExhaustedError
from google.genai import errors

from app.limits import explain_limit


def quota_error(quota: str, delay: str | None = "46648s", kind=errors.ClientError):
    """The error that Gemini sends when a request limit is reached."""
    details = [{"@type": "QuotaFailure", "violations": [{"quotaId": quota}]}]
    if delay:
        details.append({"@type": "RetryInfo", "retryDelay": delay})
    body = {"error": {"code": 429, "message": "SECRET", "details": details}}
    error = errors.ClientError(429, body)
    return error if kind is errors.ClientError else kind(error)


DAY = "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
MINUTE = "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"


@pytest.mark.parametrize("kind", [errors.ClientError, _ResourceExhaustedError])
@pytest.mark.parametrize(
    ("delay", "wait"),
    [
        ("46648s", "in about 13 hours"),
        ("3700.5s", "in about 1 hour."),
        ("40s", "in about 1 hour."),
        (None, "tomorrow"),
    ],
)
def test_the_daily_limit_says_when_to_come_back(kind, delay, wait):
    message = explain_limit(quota_error(DAY, delay, kind))
    assert "today" in message and wait in message
    assert "minute" not in message and "SECRET" not in message


@pytest.mark.parametrize(
    "error",
    [
        quota_error(MINUTE, "30s"),
        errors.ServerError(503, {"error": {"message": "overloaded"}}),
    ],
    ids=["per-minute", "overloaded"],
)
def test_short_limits_say_to_try_again_in_a_minute(error):
    assert "in a minute" in explain_limit(error)


def test_other_errors_are_not_about_a_limit():
    assert explain_limit(RuntimeError("PerDay")) is None
    assert explain_limit(errors.ClientError(400, {"error": {}})) is None
