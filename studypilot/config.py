"""All settings in one place, read from environment variables / the .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = PROJECT_ROOT / "sample_data"
FONT_DIR = PROJECT_ROOT / "assets" / "fonts"

# --- Files ---------------------------------------------------------------
MAX_FILE_MB = 50
MAX_UNPACKED_MB = 200  # a PPTX is a zip file, and a tiny one can hide a huge one
MAX_XML_MB = 50  # XML needs many times its own size in memory
WORDS_PER_MINUTE = 200  # typical careful-reading speed

# --- Chunking --------------------------------------------------------------
CHUNK_WORDS = 160  # about 220 tokens, well under the embedding model's 512 limit
CHUNK_OVERLAP_WORDS = 35

# --- Embeddings and retrieval ------------------------------------------------
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
TOP_K = 5
TOP_K_FOR_LISTS = 10  # "list all the ways to..." needs pages that only mention the subject
# The two numbers below were chosen by measurement, not by feel.
# Run `python scripts/evaluate_retrieval.py` to see the evidence.
KEYWORD_WEIGHT = 0.5  # how much exact word matches count next to meaning
# If even the best chunk is less similar than this, the question is unrelated to the
# material. It is set low on purpose: wrongly refusing a real question is worse than
# passing an odd one on to the language model, which makes the final check.
MIN_SIMILARITY = 0.48


@dataclass(frozen=True)
class Provider:
    """A free LLM service that speaks the OpenAI chat format."""

    name: str
    label: str
    base_url: str
    default_model: str
    key_env: str | None  # None means no key is needed
    key_url: str = ""
    max_tokens_param: str = "max_tokens"
    extra_params: dict = field(default_factory=dict)


PROVIDERS: dict[str, Provider] = {
    "groq": Provider(
        name="groq",
        label="Groq",
        base_url="https://api.groq.com/openai/v1",
        default_model="openai/gpt-oss-120b",
        key_env="GROQ_API_KEY",
        key_url="https://console.groq.com/keys",
        max_tokens_param="max_completion_tokens",
        extra_params={"reasoning_effort": "low"},
    ),
    "gemini": Provider(
        name="gemini",
        label="Google Gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        default_model="gemini-3.8-flash",
        key_env="GEMINI_API_KEY",
        key_url="https://aistudio.google.com/apikey",
        extra_params={"reasoning_effort": "low"},
    ),
    "ollama": Provider(
        name="ollama",
        label="Ollama (local)",
        base_url="http://localhost:11434/v1",
        default_model="llama3.2:3b",
        key_env=None,
        key_url="https://ollama.com",
    ),
    "custom": Provider(
        name="custom",
        label="Custom server",
        base_url="",
        default_model="",
        key_env="LLM_API_KEY",
    ),
}


@dataclass(frozen=True)
class LLMSettings:
    provider: Provider
    model: str
    base_url: str
    api_key: str | None

    @property
    def is_ready(self) -> bool:
        """True when there is enough configuration to try a request."""
        if not self.base_url or not self.model:
            return False
        if self.provider.name in ("ollama", "custom"):
            return True  # local servers usually need no key
        return bool(self.api_key)


def load_environment() -> None:
    """Load .env once at start-up. Real environment variables win over the file."""
    load_dotenv(PROJECT_ROOT / ".env", override=False)


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def get_llm_settings(
    provider_name: str | None = None, api_key: str | None = None
) -> LLMSettings:
    """Work out which LLM to use.

    Order: explicit arguments (a key typed into the app) > LLM_PROVIDER >
    whichever key is present > Groq with no key (the UI then explains what to do).
    """
    name = (provider_name or _env("LLM_PROVIDER")).lower()
    if name not in PROVIDERS:
        name = "gemini" if _env("GEMINI_API_KEY") and not _env("GROQ_API_KEY") else "groq"
    provider = PROVIDERS[name]

    key = (api_key or "").strip() or (_env(provider.key_env) if provider.key_env else "")
    # A model/base URL override belongs to the provider chosen in the environment,
    # so ignore it when the student picked a different provider in the app.
    env_provider = _env("LLM_PROVIDER").lower()
    override_applies = provider_name is None or provider_name == env_provider
    model = (_env("LLM_MODEL") if override_applies else "") or provider.default_model
    base_url = (_env("LLM_BASE_URL") if override_applies else "") or provider.base_url
    return LLMSettings(provider=provider, model=model, base_url=base_url, api_key=key or None)


def data_dir() -> Path:
    """Folder for uploads, vectors and progress (outside the repo by default)."""
    custom = _env("STUDYPILOT_DATA_DIR")
    return Path(custom).expanduser() if custom else Path.home() / ".studypilot"


def model_cache_dir() -> Path:
    custom = _env("FASTEMBED_CACHE_PATH")
    return Path(custom).expanduser() if custom else Path.home() / ".cache" / "studypilot" / "models"


def is_multiuser() -> bool:
    return _env("STUDYPILOT_MULTIUSER").lower() in ("1", "true", "yes")


@dataclass(frozen=True)
class Limits:
    """How much one person can store. A public site shares one small server."""

    pages: int  # per file
    words: int  # per file
    files: int


PRIVATE_LIMITS = Limits(pages=1_000, words=500_000, files=500)
PUBLIC_LIMITS = Limits(pages=300, words=120_000, files=10)


def limits() -> Limits:
    return PUBLIC_LIMITS if is_multiuser() else PRIVATE_LIMITS


# Requests per hour with the site owner's key on a public site. A 7-question exam uses about 3.
SHARED_REQUESTS_PER_VISITOR = 40
SHARED_REQUESTS_TOTAL = 200
