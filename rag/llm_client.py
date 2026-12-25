"""Chat completion calls to the configured LLM."""
from contextvars import ContextVar

from utils import config, llm_api
from utils.llm_api import LLMError


# The web backend sets this to False for a patient who has not allowed their
# records to be sent to an external model. The console always allows it.
external_ai_allowed = ContextVar("external_ai_allowed", default=True)


class LLMClient:

    @staticmethod
    def is_configured():
        return bool(external_ai_allowed.get() and config.LLM_API_KEY and config.LLM_MODEL
                    and config.LLM_BASE_URL)

    @staticmethod
    def chat(system_prompt, user_prompt, json_mode=False):
        """Return (text, model_name). Raises LLMError on any failure."""
        payload = {
            "model": config.LLM_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_completion_tokens": config.LLM_MAX_OUTPUT_TOKENS,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        body = llm_api.post("/chat/completions", payload)

        try:
            choice = body["choices"][0]
            text = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise LLMError("Unexpected response from the LLM server.") from error

        if choice.get("finish_reason") == "length":
            raise LLMError(
                "The model response was cut off at the output token limit.")
        if not isinstance(text, str) or not text.strip():
            raise LLMError("The model returned an empty response.")

        return text.strip(), body.get("model", config.LLM_MODEL)
