"""Translate provider failures into safe, actionable API errors."""

from ..errors import BadGateway, ServiceUnavailable, TooManyRequests


def translate_ai_error(error, *, fallback_code: str, fallback_message: str):
    """Map Groq's HTTP status without exposing provider response bodies or secrets."""
    status = getattr(error, "status_code", None)

    if status == 429:
        return TooManyRequests(
            "The AI service has reached its current usage limit. Wait a moment and try again, or check Groq usage and limits.",
            code="ai_rate_limited",
        )
    if status == 498:
        return ServiceUnavailable(
            "The AI service is temporarily at capacity. Please try again shortly.",
            code="ai_provider_busy",
        )
    if status in {401, 403}:
        return ServiceUnavailable(
            "The AI provider rejected the server credentials or permissions. Check the Groq key and model access.",
            code="ai_provider_auth_error",
        )
    if status == 404:
        return ServiceUnavailable(
            "The configured AI model is unavailable. Check the model setting on the server.",
            code="ai_model_unavailable",
        )

    return BadGateway(fallback_message, code=fallback_code)
