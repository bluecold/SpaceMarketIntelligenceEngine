"""
Launch calendar from Launch Library 2 (The Space Devs, https://ll.thespacedevs.com). Informational only.

Free access without a key, 15 requests/hour per IP. One request covers the whole universe: the next ~100 launches
worldwide plus the last few days (so results are recorded), which are then matched to tickers with the
`launch_*` fields of TickerConfig. Nothing here feeds the SMI, the signal band or the backtest.

LL2 reports a date (`net`, no earlier than) with a precision. For coarse precisions `net` is the END of the period
("Quarter 1" of 2027 = 2027-03-31), so a date that gets more precise usually moves earlier without any change of plan.
"""
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from pydantic import BaseModel

from app.collectors.base import SourceError, SourceIncompatibleError
from app.config import INITIAL_TICKERS, settings

# Precisions that name a calendar day; anything else is only a period
EXACT_PRECISIONS = {"Second", "Minute", "Hour"}
DATED_PRECISIONS = EXACT_PRECISIONS | {"Day"}
# LL2 statuses of a launch that still has to happen with a date someone stands behind ("TBD" is a placeholder)
CONFIRMED_STATUSES = {"Go", "TBC"}


class LaunchRateLimitedError(SourceError):
    kind = "RATE_LIMITED"


class LaunchData(BaseModel):
    ticker: str
    launch_id: str
    name: str
    provider: Optional[str] = None
    vehicle: Optional[str] = None
    status: Optional[str] = None
    net: datetime                      # Naive UTC
    net_precision: Optional[str] = None


def period_start(net: datetime, precision: Optional[str]) -> Optional[datetime]:
    """Earliest moment the reported date allows, or None for a precision that cannot be placed (fiscal year)."""
    p = precision or ""
    if p in EXACT_PRECISIONS:
        return net
    day = net.replace(hour=0, minute=0, second=0, microsecond=0)
    if p == "Day":
        return day
    if p == "Month":
        return day.replace(day=1)
    if p.startswith("Quarter"):
        return day.replace(month=3 * ((net.month - 1) // 3) + 1, day=1)
    if p.startswith("Year Half"):
        return day.replace(month=1 if net.month <= 6 else 7, day=1)
    if p == "Year":
        return day.replace(month=1, day=1)
    return None


def slip_days(old_net: datetime, new_net: datetime, new_precision: Optional[str]) -> Optional[float]:
    """Days a launch slipped for certain: from the old date (end of its period) to the earliest moment of the new
    one. None when the change is under a day or only makes the date more or less precise."""
    start = period_start(new_net, new_precision)
    if start is None:
        return None
    days = (start - old_net).total_seconds() / 86400.0
    return round(days, 1) if days >= 1.0 else None


def match_tickers(launch: Dict[str, Any]) -> List[str]:
    """Tickers a launch matters to: its own rockets (by provider, optionally limited to some vehicles) or its payload."""
    provider = ((launch.get("launch_service_provider") or {}).get("name") or "").lower()
    config = ((launch.get("rocket") or {}).get("configuration") or {})
    vehicle = f"{config.get('name') or ''} {config.get('full_name') or ''}".lower()
    payload = f"{launch.get('name') or ''} {(launch.get('mission') or {}).get('name') or ''}".lower()
    out = []
    for cfg in INITIAL_TICKERS:
        own = bool(cfg.launch_provider) and provider == cfg.launch_provider.lower() and (
            not cfg.launch_vehicles or any(v.lower() in vehicle for v in cfg.launch_vehicles))
        cargo = any(re.search(rf"\b{re.escape(t.lower())}", payload) for t in cfg.launch_payload_terms)
        if own or cargo:
            out.append(cfg.symbol)
    return out


def parse_launches(payload: Any) -> List[LaunchData]:
    rows = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise SourceIncompatibleError("Launch Library 2: response has no results list")
    out = []
    for r in rows:
        if not r.get("id") or not r.get("net"):
            continue
        net = datetime.fromisoformat(str(r["net"]).replace("Z", "+00:00"))
        if net.tzinfo is not None:
            net = net.astimezone(timezone.utc).replace(tzinfo=None)
        for ticker in match_tickers(r):
            out.append(LaunchData(
                ticker=ticker, launch_id=str(r["id"]), name=r.get("name") or "?", net=net,
                provider=(r.get("launch_service_provider") or {}).get("name"),
                vehicle=((r.get("rocket") or {}).get("configuration") or {}).get("name"),
                status=(r.get("status") or {}).get("abbrev"),
                net_precision=(r.get("net_precision") or {}).get("name"),
            ))
    return out


class LaunchLibraryProvider:
    def __init__(self, base_url: Optional[str] = None, timeout: float = 30.0):
        self.base_url = (base_url or settings.LAUNCH_API_URL).rstrip("/")
        self.timeout = timeout

    async def fetch_launches(self) -> List[LaunchData]:
        since = datetime.now(timezone.utc) - timedelta(days=settings.LAUNCH_LOOKBACK_DAYS)
        params = {"net__gte": since.strftime("%Y-%m-%dT%H:%M:%SZ"), "ordering": "net", "limit": 100, "mode": "normal"}
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            resp = await client.get(f"{self.base_url}/launches/", params=params,
                                    headers={"User-Agent": "SMIE launch calendar"})
        if resp.status_code == 429:
            raise LaunchRateLimitedError("Launch Library 2: HTTP 429 (15 requests/hour per IP)")
        resp.raise_for_status()
        return parse_launches(resp.json())
