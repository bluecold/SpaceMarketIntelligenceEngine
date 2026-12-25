"""Kalshi lead/lag study (audit/sentiment_2026_10/kalshi_lead_study.py) on synthetic data: no network."""
import numpy as np
import pandas as pd
import pytest

from audit.sentiment_2026_10 import kalshi_lead_study as ks

DATES = pd.bdate_range("2026-08-03", periods=60)


def _quotes(rows):
    return pd.DataFrame([(b, a) for _, b, a in rows], columns=["bid", "ask"],
                        index=pd.DatetimeIndex([t for t, _, _ in rows]))


def test_signal_ignores_quotes_after_the_close():
    # 16:00 New York is 20:00 UTC in August
    q = _quotes([("2026-08-03 19:00", 0.49, 0.51), ("2026-08-04 20:00", 0.59, 0.61), ("2026-08-04 21:00", 0.89, 0.91)])
    s = ks.daily_signal({"A": q}, DATES[:2])
    assert list(s.index) == [DATES[1]]
    assert s.iloc[0] == pytest.approx(np.log(0.6 / 0.4))


def test_wide_extreme_and_old_quotes_are_dropped():
    wide = _quotes([("2026-08-03 19:00", 0.40, 0.60), ("2026-08-04 19:00", 0.5, 0.52)])
    extreme = _quotes([("2026-08-03 19:00", 0.0, 0.02), ("2026-08-04 19:00", 0.5, 0.52)])
    assert ks.daily_signal({"A": wide, "B": extreme}, DATES[:2]).empty
    old = _quotes([("2026-08-03 19:00", 0.49, 0.51)])
    assert ks.daily_signal({"A": old}, DATES[:10]).index.max() == DATES[2]  # the 4th close is 3 days and 1 hour later


def _panel(link, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for tk in ks.SERIES:
        for d in DATES:
            x = rng.normal()
            r = {w: rng.normal() for w in ks.WINDOWS}
            if link:
                r[link] = x + 0.3 * rng.normal()
            rows.append({"ticker": tk, "date": d, "signal": x, **r})
    return pd.DataFrame(rows)


@pytest.mark.parametrize("link, expected", [("LEAD", "LEADS"), ("SAME", "FOLLOWS"), ("LAG", "FOLLOWS")])
def test_verdict_finds_the_planted_relation(link, expected):
    p = _panel(link)
    assert ks.verdict({w: ks.rank_ic(p, w) for w in ks.WINDOWS}) == expected


def test_noise_rarely_passes_as_a_lead(monkeypatch):
    """The 95% interval allows ~2.5% false leads (measured: 3.1% in 1,460 simulations); 7.5% would mean it is broken."""
    monkeypatch.setattr(ks, "SAMPLES", 300)
    found = [ks.verdict({w: ks.rank_ic(_panel(None, seed), w) for w in ks.WINDOWS}) for seed in range(200)]
    assert found.count("LEADS") <= 15 and found.count("NO_EVIDENCE") >= 160


def test_verdict_needs_both_tickers():
    p = _panel("LEAD")
    p = p[(p["ticker"] == "RKLB") | (p["date"] < DATES[ks.MIN_DAYS_PER_TICKER - 1])]
    assert ks.verdict({w: ks.rank_ic(p, w) for w in ks.WINDOWS}) == "INSUFFICIENT_DATA"
