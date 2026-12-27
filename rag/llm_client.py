"""Questions to Claude."""
from contextvars import ContextVar

from utils import config, llm_api
from utils.llm_api import LLMError


# The web backend sets this to False for a patient who has not allowed their
# records to be sent to an external model. The console always allows it.
external_ai_allowed = ContextVar("external_ai_allowed", default=True)


class LLMClient:

    @staticmethod
    def is_configured():
        return bool(external_ai_allowed.get() and config.ANTHROPIC_API_KEY
                    and config.ANTHROPIC_MODEL)

    @staticmethod
    def chat(system_prompt, user_prompt, schema=None):
        """
        Return (text, model_name). Raises LLMError on any failure.

        With a JSON schema, the text is JSON that follows it.
        """
        output = {"effort": config.LLM_EFFORT}
        if schema:
            output["format"] = {"type": "json_schema", "schema": schema}
        response = llm_api.send(
            model=config.ANTHROPIC_MODEL,
            max_tokens=config.LLM_MAX_OUTPUT_TOKENS,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
            output_config=output,
            # A declined request is retried on the model Anthropic recommends for it.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )

        if response.stop_reason == "refusal":
            raise LLMError("The model refused the request.")
        if response.stop_reason == "max_tokens":
            raise LLMError("The model response was cut off at the output token limit.")
        if response.stop_reason != "end_turn":
            raise LLMError(f"The model stopped early: {response.stop_reason}.")

        text = "".join(block.text for block in response.content if block.type == "text")
        if not text.strip():
            raise LLMError("The model returned an empty response.")

        return text.strip(), response.model
