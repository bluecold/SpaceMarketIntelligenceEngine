"""Rules 2.2.8: revenue row renamed by Yahoo, and the check that reports incomplete financial statements."""
import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.collectors.market_provider import _fetch_fundamentals_sync, _revenue_series
from app.database.models import Base, SSISnapshotModel
from app.monitoring import freshness as fr

REF = datetime(2026, 12, 22, 18, 0)
QUARTERS = ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30"]
FULL = {"total_cash": 1.0, "total_debt": None, "free_cashflow": -1.0, "revenue_growth": 0.1, "gross_margins": 0.3}


def _income(revenue_row, revenue=(150.0, 140.0, 130.0, 120.0, 100.0)):
    return pd.DataFrame([list(revenue), [60.0, 55.0, 50.0, 45.0, 40.0]], index=[revenue_row, "Gross Profit"],
                        columns=QUARTERS)


@pytest.mark.parametrize("row", ["Total Revenue", "Operating Revenue"])
def test_revenue_is_read_under_either_name(row):
    ticker = MagicMock(quarterly_financials=_income(row), financials=None)
    with patch("yfinance.Ticker", return_value=ticker):
        data = _fetch_fundamentals_sync("RKLB")
    assert data["revenue_growth"] == pytest.approx(0.5)
    assert data["gross_margins"] == pytest.approx(0.4)


def test_annual_fallback_reads_the_renamed_row():
    ticker = MagicMock(quarterly_financials=_income("Operating Revenue").iloc[:, :2],
                       financials=_income("Operating Revenue").iloc[:, 3:])
    with patch("yfinance.Ticker", return_value=ticker):
        assert _fetch_fundamentals_sync("RKLB")["revenue_growth"] == pytest.approx(0.2)


def test_total_revenue_wins_unless_its_latest_value_is_empty():
    both = pd.concat([_income("Total Revenue"), _income("Operating Revenue", (1.0,) * 5).iloc[:1]])
    assert _revenue_series(both).iloc[0] == 150.0
    both.loc["Total Revenue", QUARTERS[0]] = float("nan")
    assert _revenue_series(both).iloc[0] == 1.0
    assert _revenue_series(_income("Something Else")) is None and _revenue_series(None) is None


def test_status_names_the_missing_fields():
    assert fr.fundamentals_status(FULL)["status"] == fr.OK  # unknown debt alone is not a problem
    partial = fr.fundamentals_status({**FULL, "revenue_growth": None, "gross_margins": None})
    assert partial["status"] == fr.INCOMPLETE and partial["missing"] == ["revenue growth", "gross margin"]
    assert fr.fundamentals_status({"total_cash": None})["status"] == fr.NO_DATA
    assert fr.fundamentals_status(None)["status"] == fr.NOT_APPLICABLE


def test_alert_uses_the_payload_of_the_current_run_and_health_the_stored_one():
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    db = sessionmaker(bind=eng)()
    try:
        assert fr.check_fundamentals(db, "ASTS", REF)["status"] == fr.NOT_APPLICABLE
        db.add(SSISnapshotModel(ticker="ASTS", timestamp=REF - timedelta(minutes=5), ssi=50.0, signal="HOLD", confidence=50.0,
                                data_completeness=50.0,
                                fundamentals_data=json.dumps({**FULL, "revenue_growth": None})))
        db.commit()
        stored = fr.ticker_source_checks(db, "ASTS", REF)["fundamentals"]
        assert stored["status"] == fr.INCOMPLETE
        assert "Fundamentals: statements without revenue growth" in (
            fr.build_freshness_alert("ASTS", {"fundamentals": stored})["message"])
        assert "fundamentals:ASTS" in fr.evaluate_data_freshness(db, now=REF)["problems"]
        assert fr.ticker_source_checks(db, "ASTS", REF, fundamentals=FULL)["fundamentals"]["status"] == fr.OK
    finally:
        db.close()
        eng.dispose()
