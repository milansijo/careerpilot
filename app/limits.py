"""Explains Gemini's request limits. Used by both apps."""

import re


def explain_limit(error: Exception) -> str | None:
    """Say when to try again if Gemini is busy or a limit was reached, else None."""
    if getattr(error, "code", None) not in (429, 503):
        return None
    details = str(error)
    if "PerDay" not in details:
        return "The AI service is busy or its request limit was reached. Try again in a minute."
    # Such as 'retryDelay': '46648s'
    delay = re.search(r"retryDelay\W+(\d+)", details)
    wait = "tomorrow"
    if delay:
        hours = max(1, round(int(delay[1]) / 3600))
        wait = f"in about {hours} hour{'s' if hours > 1 else ''}"
    return f"The AI service has no free requests left for today. Try again {wait}."
