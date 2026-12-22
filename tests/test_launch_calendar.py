"""Launch calendar (Launch Library 2): matching, date-change history and the informational modifier."""
import asyncio
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from app.collectors.base import SourceIncompatibleError
from app.collectors.launch_provider import LaunchData, parse_launches, slip_days
from app.config import settings
from app.database.connection import SessionLocal, init_db
from app.database.models import LaunchChangeModel, LaunchModel
from app.database.repository import get_upcoming_launches, save_launches
from app.jobs.runner import ingest_launch_calendar, launch_context_for_ticker
from app.scoring.signal import generate_signal_and_explanation

NOW = datetime(2026, 12, 22, 19, 0)


@pytest.fixture
def db(monkeypatch):
    monkeypatch.setattr(settings, "LAUNCH_CALENDAR_ENABLED", True)
    init_db()
    s = SessionLocal()

    def clean():
        s.query(LaunchModel).delete()
        s.query(LaunchChangeModel).delete()
        s.commit()
    clean()
    yield s
    s.rollback()
    clean()
    s.close()


def _raw(name, provider, vehicle, net="2026-12-23T01:45:00Z", status="Go", precision="Minute"):
    return {"id": name, "name": name, "net": net, "status": {"abbrev": status}, "net_precision": {"name": precision},
            "launch_service_provider": {"name": provider}, "rocket": {"configuration": {"name": vehicle}},
            "mission": {"name": name}}


def _launch(net, precision="Minute", status="Go", ticker="RKLB", lid="L1"):
    return LaunchData(ticker=ticker, launch_id=lid, name="Electron | Test", status=status, net=net, net_precision=precision)


def test_launches_are_matched_to_tickers():
    rows = parse_launches({"results": [
        _raw("Electron | LOXSAT 1", "Rocket Lab", "Electron"),
        _raw("Falcon 9 Block 5 | Starlink Group 15-21", "SpaceX", "Falcon 9"),
        _raw("Starship | Flight 17", "SpaceX", "Starship"),
        _raw("New Glenn | BlueBird 17-19 (Block 2 #12-14)", "Blue Origin", "New Glenn"),
        _raw("Long March 2C | Unknown Payload", "CASC", "Long March 2"),
    ]})
    assert [(r.ticker, r.name.split(" |")[0]) for r in rows] == [
        ("RKLB", "Electron"), ("SPCX", "Starship"), ("ASTS", "New Glenn")]
    assert rows[0].net == datetime(2026, 12, 23, 1, 45)
    with pytest.raises(SourceIncompatibleError):
        parse_launches({"detail": "changed"})


def test_only_certain_slips_count():
    q1 = datetime(2027, 3, 31)
    assert slip_days(q1, datetime(2027, 3, 10, 5), "Minute") is None          # more precise, inside the quarter
    assert slip_days(datetime(2027, 1, 29), datetime(2027, 1, 31), "Month") is None  # less precise, same month
    assert slip_days(q1, datetime(2027, 6, 30), "Quarter 2") == 1.0            # next quarter starts the day after
    assert slip_days(datetime(2026, 12, 26, 5), datetime(2027, 1, 7, 5), "Hour") == 12.0
    assert slip_days(datetime(2026, 12, 26, 5), datetime(2026, 12, 26, 9), "Hour") is None
    assert slip_days(q1, datetime(2027, 9, 30), "Fiscal Year") is None


def test_changes_are_recorded_once(db):
    first = datetime(2026, 12, 26, 5)
    assert save_launches(db, [_launch(first)], now=NOW) == []
    assert save_launches(db, [_launch(first)], now=NOW) == []
    changes = save_launches(db, [_launch(datetime(2027, 1, 7, 5), status="TBC")], now=NOW)
    assert [(c.old_net, c.slip_days, c.new_status) for c in changes] == [(first, 12.0, "TBC")]
    assert db.query(LaunchModel).count() == 1 and db.query(LaunchChangeModel).count() == 1
    slips = launch_context_for_ticker(db, "RKLB", now=NOW)["slips"]
    assert slips[0]["old"] == "2026-12-26" and slips[0]["new"] == "2027-01-07"
    assert launch_context_for_ticker(db, "RKLB", now=NOW + timedelta(days=6))["slips"] == []


@pytest.mark.parametrize("net,precision,status,expected", [
    (datetime(2026, 12, 23, 1, 45), "Minute", "Go", 0),     # 20:45 of the same day in New York
    (datetime(2026, 12, 25), "Day", "TBC", 3),
    (datetime(2026, 12, 22), "Day", "Go", 0),               # dated today without a time: still ahead
    (datetime(2026, 12, 22, 18, 0), "Minute", "Go", None),  # already past
    (datetime(2026, 12, 27, 5), "Hour", "Go", None),        # outside LAUNCH_WARNING_DAYS
    (datetime(2026, 12, 24), "Day", "TBD", None),           # placeholder date
    (datetime(2026, 12, 24), "Month", "Go", None),          # only a period
])
def test_upcoming_launch_window(db, net, precision, status, expected):
    save_launches(db, [_launch(net, precision, status)], now=NOW)
    upcoming = launch_context_for_ticker(db, "RKLB", now=NOW)["upcoming"]
    assert (upcoming["days"] if upcoming else None) == expected


def test_unconfirmed_rows_are_not_shown(db):
    save_launches(db, [_launch(datetime(2026, 12, 25, 5))], now=NOW - timedelta(hours=settings.LAUNCH_STALE_HOURS + 1))
    assert get_upcoming_launches(db, "RKLB", now=NOW) == []


def test_ingest_reuses_a_recent_calendar_and_can_be_disabled(db, monkeypatch):
    calls = []

    class Provider:
        async def fetch_launches(self):
            calls.append(1)
            return [_launch(datetime(2030, 1, 1))]

    run = lambda **k: asyncio.run(ingest_launch_calendar(db, Provider(), **k))["status"]
    assert [run(), run(), run(force=True)] == ["ok", "skipped", "ok"] and len(calls) == 2
    monkeypatch.setattr(settings, "LAUNCH_CALENDAR_ENABLED", False)
    assert run(force=True) == "skipped" and launch_context_for_ticker(db, "RKLB") == {}


@pytest.mark.parametrize("smi", [20.0, 50.0, 72.0, 90.0])
def test_calendar_never_changes_the_band_or_the_alerts(smi):
    kwargs = dict(ticker="RKLB", smi=smi, data_quality=100.0, news_score=smi,
                  indicators={"price": 50.0, "status": "AVAILABLE", "rsi14": 55.0})
    ctx = {"upcoming": {"name": "Electron | X", "status": "Go", "days": 2, "when": "2026-12-24"},
           "slips": [{"name": "Neutron", "slip_days": 90.0, "old": "2026-12-31", "new": "2027-03-31"}]}
    plain, flagged = generate_signal_and_explanation(**kwargs), generate_signal_and_explanation(**kwargs, launch_context=ctx)
    assert flagged["signal_modifier"] == "LAUNCH IN 2D" and plain["signal_modifier"] is None
    assert flagged["base_signal"] == plain["base_signal"] and flagged["alerts"] == plain["alerts"]
    assert "slipped at least 90 day(s): Neutron" in flagged["explanation"]


def test_scoring_and_backtest_never_read_the_calendar():
    root = Path(__file__).resolve().parents[1] / "app"
    for f in [*(root / "scoring").glob("*.py"), *(root / "backtesting").glob("*.py"), *(root / "technical").glob("*.py")]:
        text = f.read_text(encoding="utf-8")
        assert "LaunchModel" not in text and "LaunchChangeModel" not in text and "launch_provider" not in text, f.name
