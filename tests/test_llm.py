"""The LLM layer is tested against a small local HTTP server, not a mocked library,
so real status codes travel through the real client."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from helpers import FakeLLM
from studypilot import config
from studypilot.errors import (
    BadLLMOutputError,
    DailyLimitError,
    InvalidKeyError,
    LLMConnectionError,
    LLMError,
    MissingKeyError,
    RateLimitedError,
)
from studypilot.llm import OpenAICompatibleLLM, chat_json, extract_json


@pytest.fixture
def server():
    """Replies with server.script items in order: (status, body) or a plain string."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.requests.append(body)
            item = self.server.script.pop(0)
            status, payload = item if isinstance(item, tuple) else (200, chat_reply(item))
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    http.script, http.requests = [], []
    threading.Thread(target=http.serve_forever, args=(0.01,), daemon=True).start()
    yield http
    http.shutdown()
    http.server_close()


def chat_reply(text, finish="stop"):
    return {"id": "x", "object": "chat.completion", "created": 0, "model": "m", "choices": [
        {"index": 0, "finish_reason": finish, "message": {"role": "assistant", "content": text}}]}


def client(server, provider="custom", extra=None):
    base = config.PROVIDERS[provider]
    provider_copy = config.Provider(**{**base.__dict__, "extra_params": extra or {}})
    url = f"http://127.0.0.1:{server.server_port}/v1"
    llm = OpenAICompatibleLLM(config.LLMSettings(provider_copy, "test-model", url, "key"))
    llm._client = llm._client.with_options(max_retries=0)
    return llm


USER = [{"role": "user", "content": "hi"}]


def test_sends_system_prompt_and_model(server):
    server.script = ["hello"]
    assert client(server).chat("be kind", USER) == "hello"
    sent = server.requests[0]
    assert sent["model"] == "test-model"
    assert sent["messages"][0] == {"role": "system", "content": "be kind"}


@pytest.mark.parametrize(
    "status, body, error",
    [
        (401, "bad key", InvalidKeyError),
        (403, "no access", InvalidKeyError),
        (429, "slow down", RateLimitedError),
        (429, "Rate limit reached for model `m` on requests per day (RPD): Limit 100, Used 100", DailyLimitError),
        (413, "Request too large on tokens per minute (TPM)", LLMError),
        (404, "no such model", LLMError),
        (400, "API key not valid. Please pass a valid API key.", InvalidKeyError),
        (400, "too long", LLMError),
        (500, "oops", LLMError),
    ],
)
def test_http_errors_become_friendly_messages(server, status, body, error):
    server.script = [(status, {"error": {"message": body}})] * 2
    with pytest.raises(error) as caught:
        client(server).chat("s", USER)
    assert "Traceback" not in str(caught.value) and len(str(caught.value)) > 20


def test_unreachable_server():
    settings = config.LLMSettings(config.PROVIDERS["ollama"], "m", "http://127.0.0.1:9/v1", None)
    with pytest.raises(LLMConnectionError, match="Ollama"):
        OpenAICompatibleLLM(settings).chat("s", USER)


def test_unsupported_options_are_dropped_and_retried(server):
    server.script = [(400, {"error": {"message": "reasoning_effort is not supported"}}), "fine"]
    assert client(server, extra={"reasoning_effort": "low"}).chat("s", USER, json_mode=True) == "fine"
    assert "reasoning_effort" in server.requests[0] and "response_format" in server.requests[0]
    assert "reasoning_effort" not in server.requests[1] and "response_format" not in server.requests[1]


def test_empty_cut_off_reply_is_retried_with_more_room(server):
    server.script = [(200, chat_reply("", "length")), "now it fits"]
    assert client(server).chat("s", USER, max_tokens=100) == "now it fits"
    assert server.requests[1]["max_tokens"] == 200


def test_empty_reply_is_an_error(server):
    server.script = [""]
    with pytest.raises(BadLLMOutputError):
        client(server).chat("s", USER)


def test_hidden_reasoning_is_removed(server):
    server.script = ["<think>let me see\n...</think>\nThe answer"]
    assert client(server).chat("s", USER) == "The answer"


# --- Settings ---------------------------------------------------------------------------
def test_missing_key_message_says_where_to_get_one():
    with pytest.raises(MissingKeyError, match="console.groq.com"):
        OpenAICompatibleLLM(config.get_llm_settings())


def test_provider_is_chosen_from_the_key_that_exists(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    assert config.get_llm_settings().provider.name == "gemini"
    monkeypatch.setenv("GROQ_API_KEY", "q")
    assert config.get_llm_settings().provider.name == "groq"
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    settings = config.get_llm_settings()
    assert settings.provider.name == "ollama" and settings.is_ready


def test_key_typed_in_the_app_wins(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "from-env")
    monkeypatch.setenv("LLM_MODEL", "special-model")
    typed = config.get_llm_settings("gemini", "typed")
    assert (typed.provider.name, typed.api_key) == ("gemini", "typed")
    assert typed.model == config.PROVIDERS["gemini"].default_model  # not Groq's override


def test_blank_key_counts_as_missing(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "   ")
    assert not config.get_llm_settings().is_ready


# --- JSON -----------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text",
    ['{"a": 1}', '```json\n{"a": 1}\n```', 'Sure! Here it is:\n{"a": 1}\nHope that helps', '{"a": 1,}'],
)
def test_extract_json_tolerates_wrapping(text):
    assert extract_json(text) == {"a": 1}


def test_extract_json_rejects_garbage():
    for text in ("no json here", '{"a": '):
        with pytest.raises(ValueError):
            extract_json(text)


def test_chat_json_tells_the_model_what_was_wrong():
    llm = FakeLLM("oops", {"value": 3})
    assert chat_json(llm, "s", "u", lambda data: data["value"]) == 3
    assert "no JSON object" in llm.calls[1]["messages"][-1]["content"]


def test_chat_json_gives_up_after_two_tries():
    with pytest.raises(BadLLMOutputError):
        chat_json(FakeLLM("oops", "oops again"), "s", "u", lambda data: data)
