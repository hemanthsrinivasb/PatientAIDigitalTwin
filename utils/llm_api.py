"""Calls to the Claude API through the official SDK, which handles timeouts and retries."""
import anthropic

from utils import config

# Fixed here so that nothing in the environment can send record text elsewhere.
API_URL = "https://api.anthropic.com"


class LLMError(RuntimeError):
    """Raised when an LLM request cannot be completed."""


def send(**request):
    """
    Send one Messages request and return the complete response.

    Requests and responses are never logged: they can contain patient information.
    """
    if not config.ANTHROPIC_API_KEY:
        raise LLMError("ANTHROPIC_API_KEY must be set in .env.")
    client = anthropic.Anthropic(
        api_key=config.ANTHROPIC_API_KEY, base_url=API_URL,
        timeout=config.LLM_TIMEOUT_SECONDS, max_retries=config.LLM_MAX_RETRIES)
    try:
        with client.beta.messages.stream(**request) as stream:
            return stream.get_final_message()
    except anthropic.APIStatusError as error:
        raise LLMError(f"LLM request failed: HTTP {error.status_code}.") from error
    except anthropic.APIError as error:
        raise LLMError(f"LLM request failed: {type(error).__name__}.") from error
