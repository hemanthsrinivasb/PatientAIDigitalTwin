"""Minimal HTTP client for an OpenAI-compatible LLM server, with timeout and bounded retries."""
import logging
import time

import requests
import urllib3

from utils import config

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Raised when an LLM request cannot be completed."""


def post(path, payload):
    """
    POST to the LLM server and return the decoded JSON body.

    Payloads and response bodies are never logged: they can contain
    patient information.
    """
    if not (config.LLM_API_KEY and config.LLM_BASE_URL):
        raise LLMError("LLM_API_KEY and LLM_BASE_URL must be set in .env.")
    if not config.LLM_VERIFY_SSL:
        # Chosen in .env; one warning per request would only clutter the console.
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    url = f"{config.LLM_BASE_URL}{path}"
    headers = {"Authorization": f"Bearer {config.LLM_API_KEY}"}
    attempts = config.LLM_MAX_RETRIES + 1

    for attempt in range(1, attempts + 1):
        try:
            response = requests.post(
                url, json=payload, headers=headers,
                timeout=config.LLM_TIMEOUT_SECONDS,
                verify=config.LLM_VERIFY_SSL)
        except requests.RequestException as error:
            failure = f"network error ({type(error).__name__})"
        else:
            if response.status_code == 200:
                try:
                    return response.json()
                except ValueError as error:
                    raise LLMError("The LLM server returned invalid JSON.") from error
            failure = f"HTTP {response.status_code}"
            if response.status_code != 429 and response.status_code < 500:
                if "ContentPolicyViolation" in response.text:
                    failure += ", blocked by the server's content filter"
                raise LLMError(f"LLM request failed: {failure}.")

        if attempt < attempts:
            logger.warning("LLM request failed: %s. Retrying.", failure)
            time.sleep(min(2 ** (attempt - 1), 8))

    raise LLMError(f"LLM request failed after {attempts} attempts: {failure}.")
