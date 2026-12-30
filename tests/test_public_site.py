"""Rules that matter only when strangers share one server."""

import os
import time

import pytest

from helpers import FakeLLM
from studypilot.errors import RateLimitedError
from studypilot.quota import HOUR, HourlyQuota, SharedLLM
from studypilot.spaces import open_space, remove_old_spaces


def test_one_visitor_cannot_use_everything():
    quota = HourlyQuota(per_visitor=2, total=10)
    quota.take("ann", now=0)
    quota.take("ann", now=1)
    with pytest.raises(RateLimitedError, match="allowance"):
        quota.take("ann", now=2)
    quota.take("ben", now=3)  # others are not affected
    quota.take("ann", now=HOUR + 0.5)  # the first request is more than an hour old


def test_opening_the_site_again_does_not_reset_the_total():
    quota = HourlyQuota(per_visitor=2, total=3)
    for number in range(3):
        quota.take(f"new visitor {number}", now=0)
    with pytest.raises(RateLimitedError):
        quota.take("new visitor 4", now=1)


def test_requests_over_the_limit_never_reach_the_model():
    llm = FakeLLM("one", "two")
    shared = SharedLLM(llm, HourlyQuota(per_visitor=1, total=5), "ann")
    assert shared.chat("system", []) == "one"
    with pytest.raises(RateLimitedError):
        shared.chat("system", [])
    assert len(llm.calls) == 1


# --- Private spaces ---------------------------------------------------------------------
def test_a_space_the_server_made_can_be_opened_again(tmp_path):
    space = open_space(tmp_path, "")
    (space / "file.txt").write_text("mine")
    assert open_space(tmp_path, space.name) == space


@pytest.mark.parametrize("code", ["aaaaaaaaaaaaaaaa", "../../secret", "..", "short", "", "a" * 500,
                                  "C:\\Windows\\System32"])
def test_made_up_codes_get_a_new_space(tmp_path, code):
    root = tmp_path / "spaces"
    space = open_space(root, code)
    assert space.parent == root and space.name != code and len(space.name) >= 20


def test_only_unused_spaces_are_removed(tmp_path):
    old, used = open_space(tmp_path, ""), open_space(tmp_path, "")
    (tmp_path / "not a space").mkdir()
    now = time.time()
    for folder in (old, tmp_path / "not a space"):
        os.utime(folder, (now - 8 * 86_400, now - 8 * 86_400))
    assert remove_old_spaces(tmp_path) == 1
    assert not old.exists() and used.exists() and (tmp_path / "not a space").exists()
    assert remove_old_spaces(tmp_path / "missing") == 0
