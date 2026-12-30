import pytest

from helpers import FakeEmbedder, make_pdf
from studypilot.library import Library
from studypilot.retrieval import Retriever
from studypilot.storage import Database

PAGES = [
    "Gradient Descent\nGradient descent lowers the loss with small steps downhill.\nThe learning rate sets the step size.",
    "Overfitting\nOverfitting means the model memorises noise in the training data.\nRegularisation reduces overfitting.",
    "Decision Trees\nA decision tree asks yes or no questions.\nGini impurity measures how mixed a group is.",
]


@pytest.fixture(autouse=True)
def no_real_keys(monkeypatch):
    """Tests must never use the developer's own keys or data folder."""
    for name in ("GROQ_API_KEY", "GEMINI_API_KEY", "LLM_API_KEY", "LLM_PROVIDER", "LLM_MODEL",
                 "LLM_BASE_URL", "STUDYPILOT_MULTIUSER"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def library(tmp_path):
    return Library(tmp_path / "docs", FakeEmbedder())


@pytest.fixture
def document(library):
    return library.add("lecture.pdf", make_pdf(PAGES))


@pytest.fixture
def retriever(library, document):
    return Retriever(library.store([document.id]), library.embedder)


@pytest.fixture
def database(tmp_path):
    return Database(tmp_path / "studypilot.db")
