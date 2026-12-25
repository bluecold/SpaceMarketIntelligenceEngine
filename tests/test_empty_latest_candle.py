"""Rules 2.2.9: Yahoo sometimes serves the latest daily candle with volume but no prices."""
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from app.collectors import market_provider as mp


class _Now(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 12, 25, 1, 15, tzinfo=timezone.utc)


def _history(empty_tail, n=20):
    idx = pd.bdate_range(end="2026-12-24", periods=n, tz="America/New_York")
    df = pd.DataFrame({c: np.linspace(10, 12, n) for c in ("Open", "High", "Low", "Close")}, index=idx)
    df["Volume"] = 1000.0
    if empty_tail:
        df.iloc[-empty_tail:, :4] = np.nan
    return df


def _fetch(df):
    with patch.object(mp.yf, "Ticker", return_value=MagicMock(history=MagicMock(return_value=df))), \
            patch.object(mp, "datetime", _Now):
        return mp._fetch_market_data_sync("ASTS")


def test_complete_history_is_untouched():
    d = _fetch(_history(0))
    assert (d.status, d.candle_date, d.price, len(d.raw_df)) == ("AVAILABLE", "2026-12-24", 12.0, 20)


def test_empty_latest_candle_falls_back_to_the_last_priced_one():
    d = _fetch(_history(1))
    assert d.status == "AVAILABLE" and str(d.candle_date) == "2026-12-23"
    assert d.price == pytest.approx(11.89) and len(d.raw_df) == 19
    assert not d.raw_df["Close"].isna().any()


def test_old_prices_are_still_reported_as_stale():
    assert _fetch(_history(4)).status == "STALE"


def test_history_without_any_price_is_unavailable():
    d = _fetch(_history(20))
    assert d.status == "DATA_UNAVAILABLE" and d.price is None


def test_gaps_inside_the_history_are_kept():
    df = _history(0)
    df.iloc[5, :4] = np.nan
    assert len(mp._drop_trailing_empty_candles(df)) == 20
