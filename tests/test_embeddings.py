"""Loading the search model: quiet when normal, loud when something is wrong."""

import pytest
from loguru import logger

from studypilot.embeddings import _load_model


def fake_model(download_works):
    """Behaves like fastembed on a computer that has no copy of the model yet."""
    source = """
def load(name, cache_dir, local_files_only=False):
    if local_files_only:
        logger.error("Could not find model in cache_dir")
        raise ValueError("not on disk")
    if not download_works:
        logger.error("Download failed")
        raise ValueError("no internet")
    return "the model"
"""
    scope = {"__name__": "fastembed.common.fake", "logger": logger, "download_works": download_works}
    exec(source, scope)  # noqa: S102  # loguru decides by module name, so the name must be real
    return scope["load"]


@pytest.fixture
def messages():
    seen = []
    handler = logger.add(lambda message: seen.append(message.record["message"]))
    yield seen
    logger.remove(handler)


def test_first_run_downloads_without_a_false_alarm(messages):
    assert _load_model(fake_model(download_works=True), "name", "folder") == "the model"
    assert messages == []


def test_a_failed_download_is_still_reported(messages):
    with pytest.raises(ValueError, match="no internet"):
        _load_model(fake_model(download_works=False), "name", "folder")
    assert messages == ["Download failed"]
