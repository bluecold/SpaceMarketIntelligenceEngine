"""Rules 2.2.7: HIGH RISK relative to the ticker's own volatility, and Google News retries after HTTP 429."""
import asyncio
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from app.collectors import news_provider as np_mod
from app.collectors.news_provider import GoogleRSSNewsProvider
from app.config import settings
from app.monitoring.source_health import RATE_LIMITED, classify_source_error
from app.scoring.risk import calculate_volatility_percentile
from app.scoring.signal import generate_signal_and_explanation


def _prices(daily_moves):
    signs = np.where(np.arange(len(daily_moves)) % 2 == 0, 1, -1)
    return pd.DataFrame({"Close": 20 * np.cumprod(1 + signs * np.asarray(daily_moves))})


def test_percentile_is_relative_to_the_ticker():
    calm_then_wild = _prices(np.r_[np.full(150, 0.05), np.full(35, 0.12)])
    wild_then_calm = _prices(np.r_[np.full(150, 0.12), np.full(35, 0.05)])
    assert calculate_volatility_percentile(calm_then_wild) >= 80
    assert calculate_volatility_percentile(wild_then_calm) <= 20  # 5% a day is still ~80% annualized
    assert calculate_volatility_percentile(None) is None
    assert calculate_volatility_percentile(calm_then_wild.head(80)) is None


@pytest.mark.parametrize("smi,risk,pct,band,flag", [
    (60.0, 10.0, 40.0, "WATCH", False),       # risky stock on a normal day for it: no label
    (60.0, 10.0, 85.0, "WATCH", True),        # riskier than usual
    (60.0, 50.0, 85.0, "WATCH", True),
    (90.0, 50.0, 85.0, "STRONG BUY", True),   # the label alone never changes the band
    (90.0, 10.0, 40.0, "BUY", True),          # the absolute gate still caps, and says so
    (60.0, 10.0, None, "WATCH", True),        # no history: absolute rule as before
])
def test_high_risk_label_and_gate(smi, risk, pct, band, flag):
    res = generate_signal_and_explanation(
        ticker="ASTS", smi=smi, risk_score=risk, volatility_percentile=pct, data_quality=100.0,
        indicators={"price": 20.0, "status": "AVAILABLE", "rsi14": 55.0})
    assert res["base_signal"] == band
    assert ("HIGH RISK" in (res["signal_modifier"] or "")) is flag


@pytest.fixture
def google(monkeypatch):
    state = SimpleNamespace(replies=[], waits=[])

    class FakeClient:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def get(self, url, headers=None):
            status, hdrs = state.replies.pop(0)
            return SimpleNamespace(status_code=status, headers=hdrs, text="<rss><channel></channel></rss>")

    async def fake_sleep(seconds):
        state.waits.append(seconds)

    monkeypatch.setattr(np_mod.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(np_mod.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(settings, "NEWS_RETRY_DELAYS_SECONDS", [5.0, 20.0])
    return state


def _fetch():
    return asyncio.run(GoogleRSSNewsProvider().fetch_news("RKLB Rocket Lab", "RKLB"))


def test_retry_recovers_from_rate_limit(google):
    google.replies = [(429, {}), (200, {})]
    assert _fetch() == [] and google.waits == [5.0]


def test_retry_honours_retry_after_within_a_cap(google):
    google.replies = [(429, {"Retry-After": "30"}), (429, {"Retry-After": "3600"}), (200, {})]
    assert _fetch() == [] and google.waits == [30.0, 60.0]


def test_persistent_rate_limit_is_still_reported(google):
    google.replies = [(429, {})] * 3
    with pytest.raises(RuntimeError) as err:
        _fetch()
    assert classify_source_error(err.value) == RATE_LIMITED and google.waits == [5.0, 20.0]


def test_other_errors_are_not_retried(google):
    google.replies = [(404, {})]
    with pytest.raises(RuntimeError):
        _fetch()
    assert google.waits == []
