"""Talk to a language model. One class covers Groq, Gemini, Ollama and similar.

They all accept the OpenAI chat format, so switching provider only changes the
address, the key and the model name (see config.PROVIDERS).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any, Protocol, TypeVar

import openai

from .config import LLMSettings, is_multiuser
from .errors import (
    BadLLMOutputError,
    DailyLimitError,
    InvalidKeyError,
    LLMConnectionError,
    LLMError,
    MissingKeyError,
    RateLimitedError,
)

T = TypeVar("T")
LOCAL_PROVIDERS = ("ollama", "custom")


class LLM(Protocol):
    def chat(
        self,
        system: str,
        messages: list[dict],
        *,
        max_tokens: int = 1500,
        temperature: float = 0.2,
        json_mode: bool = False,
    ) -> str: ...


class OpenAICompatibleLLM:
    def __init__(self, settings: LLMSettings):
        if not settings.is_ready:
            raise MissingKeyError(missing_key_message(settings))
        self.settings = settings
        is_local = settings.provider.name in LOCAL_PROVIDERS
        self._client = openai.OpenAI(
            api_key=settings.api_key or "not-needed",
            base_url=settings.base_url,
            timeout=600 if is_local else 90,  # a laptop CPU needs longer than a data centre
            max_retries=0 if is_local else 2,  # waits and retries on rate limits
        )

    def chat(
        self,
        system: str,
        messages: list[dict],
        *,
        max_tokens: int = 1500,
        temperature: float = 0.2,
        json_mode: bool = False,
    ) -> str:
        required = {
            "model": self.settings.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "temperature": temperature,
        }
        optional = dict(self.settings.provider.extra_params)
        if json_mode:
            optional["response_format"] = {"type": "json_object"}

        text, was_cut_off = self._request(required, optional, max_tokens)
        if not text and was_cut_off:
            # A reasoning model can spend the whole allowance thinking. Give it more room.
            text, was_cut_off = self._request(required, optional, max_tokens * 2)
        if not text:
            raise BadLLMOutputError("The AI model returned an empty reply. Please try again.")
        return text

    def _request(self, required: dict, optional: dict, max_tokens: int) -> tuple[str, bool]:
        provider = self.settings.provider
        limit = {provider.max_tokens_param: max_tokens}
        try:
            try:
                response = self._client.chat.completions.create(**required, **limit, **optional)
            except openai.BadRequestError:
                if not optional:
                    raise
                # Not every model supports JSON mode or a reasoning setting, and Groq
                # rejects a reply that breaks JSON mode. The plain request still works.
                response = self._client.chat.completions.create(**required, **limit)
        except openai.APIError as error:
            raise translate_error(error, self.settings) from error

        if not response.choices:
            return "", False
        choice = response.choices[0]
        text = re.sub(r"<think>.*?</think>", "", choice.message.content or "", flags=re.DOTALL)
        return text.strip(), choice.finish_reason == "length"


def missing_key_message(settings: LLMSettings) -> str:
    provider = settings.provider
    if provider.name == "custom":
        return "Set LLM_BASE_URL and LLM_MODEL in your .env file to use a custom server."
    message = f"No API key found for {provider.label}. Get a free one at {provider.key_url}, then "
    if is_multiuser():  # visitors of a public site cannot edit its .env file
        return message + "paste it under “AI model” in the sidebar."
    return message + (
        f"either paste it under “AI model” in the sidebar or add {provider.key_env}=your-key "
        "to the .env file and restart the app."
    )


def translate_error(error: openai.APIError, settings: LLMSettings) -> LLMError:
    """Turn a technical API error into something the student can act on."""
    provider = settings.provider
    if isinstance(error, openai.AuthenticationError | openai.PermissionDeniedError):
        return InvalidKeyError(
            f"{provider.label} rejected the API key. Check it for missing characters, "
            f"or create a new one at {provider.key_url}."
        )
    if isinstance(error, openai.RateLimitError) and "per day" in str(error).lower():
        return DailyLimitError(
            f"You have used today's free {provider.label} allowance. It refills slowly during the "
            "day, so try again later, or connect the other provider under “AI model” in the sidebar."
        )
    if isinstance(error, openai.APIStatusError) and error.status_code == 413:
        return LLMError(f"This is too much text for {provider.label}'s free limit. Try a shorter one.")
    if isinstance(error, openai.RateLimitError):
        return RateLimitedError(
            f"You have reached {provider.label}'s free limit for now. Wait a minute and try "
            "again. If it keeps happening, today's allowance may be used up."
        )
    if isinstance(error, openai.APITimeoutError):
        return LLMConnectionError(f"{provider.label} took too long to reply. Please try again.")
    if isinstance(error, openai.APIConnectionError):
        if provider.name == "ollama":
            return LLMConnectionError(
                "Could not reach Ollama. Start it on this computer, then try again."
            )
        if provider.name == "custom":
            return LLMConnectionError(
                f"Nothing answered at {settings.base_url}. Start your AI server, then try again."
            )
        return LLMConnectionError(
            f"Could not reach {provider.label}. Check your internet connection and try again."
        )
    if isinstance(error, openai.NotFoundError):
        return LLMError(
            f"{provider.label} has no model called “{settings.model}”. "
            "Set LLM_MODEL in your .env file to one it offers."
        )
    if isinstance(error, openai.BadRequestError):
        # Google answers a wrong key with "400 API key not valid", not with a 401.
        if "api key" in str(error).lower():
            return InvalidKeyError(
                f"{provider.label} rejected the API key. Create a new one at {provider.key_url}."
            )
        return LLMError(f"{provider.label} could not process this request. Try a smaller one.")
    return LLMError(f"{provider.label} had a problem on its side. Please try again shortly.")


# --- Structured replies --------------------------------------------------------
def chat_json(
    llm: LLM,
    system: str,
    user: str,
    parse: Callable[[Any], T],
    *,
    max_tokens: int = 2500,
    temperature: float = 0.4,
) -> T:
    """Ask for JSON and check it. If it is wrong, say what is wrong and ask once more.

    `parse` receives the decoded JSON and either returns the finished object or raises
    ValueError with a reason. That reason is sent back to the model.
    """
    messages = [{"role": "user", "content": user}]
    for _attempt in range(2):
        reply = llm.chat(
            system, messages, max_tokens=max_tokens, temperature=temperature, json_mode=True
        )
        try:
            return parse(extract_json(reply))
        except (ValueError, KeyError, TypeError, AttributeError) as problem:
            messages = [
                messages[0],
                {"role": "assistant", "content": reply},
                {
                    "role": "user",
                    "content": f"That reply could not be used: {problem}. "
                    "Send the complete corrected JSON object and nothing else.",
                },
            ]
    raise BadLLMOutputError(
        "The AI model's reply was not in the expected format, even after a second try. "
        "Please try again."
    )


def extract_json(text: str) -> Any:
    """Read the first JSON object in a reply, ignoring any words or fences around it."""
    start = text.find("{")
    if start == -1:
        raise ValueError("the reply contains no JSON object")
    candidate = text[start:]
    for attempt in (candidate, re.sub(r",\s*([}\]])", r"\1", candidate)):  # stray commas
        try:
            value, _end = json.JSONDecoder(strict=False).raw_decode(attempt)
            return value
        except json.JSONDecodeError as error:
            problem = error
    raise ValueError(f"the JSON is invalid ({problem.msg} at character {problem.pos})")
