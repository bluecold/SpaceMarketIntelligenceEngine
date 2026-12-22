"""Rules 2.2.6: date-bounded news search, "crash" needs a vehicle to be a launch failure, NO SENTIMENT modifier."""
import asyncio
import urllib.parse
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.collectors import news_provider as np_mod
from app.collectors.news_provider import BaseNewsProvider, GoogleRSSNewsProvider, NewsItemData
from app.config import INITIAL_TICKERS, settings
from app.database.connection import SessionLocal
from app.database.models import NewsItemModel
from app.jobs.runner import ingest_news_for_ticker
from app.scoring.signal import generate_signal_and_explanation
from app.scoring.smi import calculate_smi
from app.sentiment.weighting import detect_catalysts


def _has_failure(title, ticker="ASTS"):
    return any(c["category"] == "LAUNCH_FAILURE" for c in detect_catalysts(f"{title}. {title}", ticker=ticker))


@pytest.mark.parametrize("title", [
    "AST SpaceMobile: Why I Remain Bullish Despite The Crash - Seeking Alpha",
    "AST SpaceMobile: Why I'm More Bullish After The Crash - Seeking Alpha",
    "Rocket Lab: The Crash Is An Opportunity",
    "Why I'm Buying Rocket Lab And Its Neutron Rocket After The Crash",
])
def test_share_price_crash_is_not_a_launch_failure(title):
    assert not _has_failure(title)


@pytest.mark.parametrize("title", [
    "Firefly rocket crashed into the ocean after launch",
    "Virgin Galactic spaceship crash kills pilot",
    "Neutron booster crash forces Rocket Lab to pause flights",
    "Rocket Lab Electron launch failure under investigation",
])
def test_vehicle_crash_is_still_a_launch_failure(title):
    assert _has_failure(title, "RKLB")


def test_google_news_search_is_bounded_by_date(monkeypatch):
    seen = []

    class FakeClient:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def get(self, url, headers=None):
            seen.append(urllib.parse.unquote(url))
            return SimpleNamespace(status_code=200, text="<rss><channel></channel></rss>")

    monkeypatch.setattr(np_mod.httpx, "AsyncClient", FakeClient)
    provider = GoogleRSSNewsProvider()
    assert asyncio.run(provider.fetch_news("SATL Satellogic", "SATL", lookback_days=3)) == []
    asyncio.run(provider.fetch_news("SATL Satellogic", "SATL"))
    assert "q=SATL Satellogic when:3d stock OR space&" in seen[0]
    assert "when:" not in seen[1]


def test_ingest_uses_the_window_and_classifies_each_article_once():
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    url = "https://example.com/test-news-window-226"
    calls, batches = [], []

    class Provider(BaseNewsProvider):
        async def fetch_news(self, query, ticker, max_results=15, lookback_days=None):
            calls.append((max_results, lookback_days))
            return [NewsItemData(ticker=ticker, title="Satellogic wins imaging deal", summary="Satellogic wins imaging deal",
                                 source="T", url=url, published_at=now - timedelta(hours=1))]

    class Classifier:
        def analyze_batch(self, texts):
            batches.append(list(texts))
            return [SimpleNamespace(score=0.8, label="BULLISH", confidence=0.9) for _ in texts]

    cfg = next(t for t in INITIAL_TICKERS if t.symbol == "SATL")
    db = SessionLocal()
    try:
        first = asyncio.run(ingest_news_for_ticker(db, cfg, Provider(), Classifier()))
        second = asyncio.run(ingest_news_for_ticker(db, cfg, Provider(), Classifier()))
        assert calls == [(settings.NEWS_MAX_RESULTS, settings.NEWS_LOOKBACK_DAYS)] * 2
        assert len(batches) == 1  # the second run found the article stored
        assert (first[0], second[0]) == (1, 0)
        assert second[1][0]["sentiment_label"] == first[1][0]["sentiment_label"]
        assert second[1][0]["sentiment_score"] == first[1][0]["sentiment_score"]
        assert second[2] == first[2]  # catalysts are still reported on every run
    finally:
        db.query(NewsItemModel).filter(NewsItemModel.url == url).delete()
        db.commit()
        db.close()


def _signal(news):
    smi = calculate_smi(news_score=news, news_count=3, momentum_score=40.0, fundamental_score=74.0)
    kwargs = dict(ticker="SATL", smi=smi["smi"], news_score=news, momentum_score=40.0, fundamental_score=74.0,
                  data_quality=smi["data_quality"], indicators={"price": 3.0, "status": "AVAILABLE", "rsi14": 55.0})
    return kwargs, smi["active_pillars"]


def test_no_sentiment_modifier_is_informational():
    kwargs, pillars = _signal(None)
    plain = generate_signal_and_explanation(**kwargs)
    flagged = generate_signal_and_explanation(**kwargs, active_pillars=pillars)
    assert flagged["signal_modifier"] == "NO SENTIMENT"
    assert flagged["base_signal"] == plain["base_signal"] == "WATCH"
    assert any("only reflects fundamentals and momentum" in r for r in flagged["reasons"])

    kwargs, pillars = _signal(60.0)
    assert generate_signal_and_explanation(**kwargs, active_pillars=pillars)["signal_modifier"] is None
