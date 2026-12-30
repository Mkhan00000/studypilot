"""Rules that matter only when strangers share one server."""

import pytest

from helpers import FakeLLM
from studypilot.errors import RateLimitedError
from studypilot.quota import HOUR, HourlyQuota, SharedLLM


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
