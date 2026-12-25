"""Do Kalshi milestone odds (Neutron for RKLB, Delta flights for SPCE) lead the stock or follow it? Read-only.

Signal, windows and verdict rule were fixed in PROJECT_CONTEXT.md (section 5, 24/12/2026) before the first run. The
only use of the result is deciding whether a shadow collector is worth building; it never feeds the SMI. Public
market data, no key. Usage, from the repo root:
    python -m audit.sentiment_2026_10.kalshi_lead_study
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Dict, List, Optional

import httpx
import numpy as np
import pandas as pd

from audit.sentiment_2026_10 import event_study_sec as es
from audit.sentiment_2026_10._common import OUTPUT_DIR
from audit.sentiment_2026_10._ic_stats import session_close_times

API = "https://api.elections.kalshi.com/trade-api/v2"
SERIES = {"RKLB": "KXRKLBLAUNCH", "SPCE": "KXSPCELAUNCH"}
MAX_SPREAD = 0.10
MID_RANGE = (0.03, 0.97)
MAX_QUOTE_AGE = pd.Timedelta(days=3)
WINDOWS = {"LEAD": (1, 1), "SAME": (0, 0), "LAG": (-1, -1), "LEAD3": (1, 3)}  # sessions relative to the signal's
MIN_DAYS_PER_TICKER = 20
BLOCK, SAMPLES, SEED = 5, 5000, 7
CHUNK_SECONDS = 90 * 86400  # hourly candles are served in bounded requests


# --- Data ---------------------------------------------------------------------------------------------

def _get(client: httpx.Client, path: str, **params) -> dict:
    for attempt in range(6):
        r = client.get(API + path, params=params)
        if r.status_code != 429:
            break
        time.sleep(1 + attempt)
    r.raise_for_status()
    return r.json()


def _ts(value: str) -> int:
    return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())


def parse_quotes(candles: List[dict]) -> pd.DataFrame:
    """bid/ask at the end of each candle, indexed by naive UTC time."""
    rows = {}
    for c in candles:
        bid, ask = ((c.get(k) or {}).get("close_dollars") for k in ("yes_bid", "yes_ask"))
        if bid is not None and ask is not None:
            rows[pd.Timestamp(c["end_period_ts"], unit="s")] = (float(bid), float(ask))
    return pd.DataFrame.from_dict(rows, orient="index", columns=["bid", "ask"]).sort_index()


def load_quotes(series: str) -> Dict[str, pd.DataFrame]:
    now = int(time.time())
    with httpx.Client(timeout=20) as client:
        markets = _get(client, "/markets", series_ticker=series, limit=1000)["markets"]

        def one(m):
            candles, start, end = [], _ts(m["open_time"]), min(now, _ts(m["close_time"]))
            while start < end:
                stop = min(end, start + CHUNK_SECONDS)
                candles += _get(client, f"/series/{series}/markets/{m['ticker']}/candlesticks",
                                start_ts=start, end_ts=stop, period_interval=60).get("candlesticks") or []
                start = stop
            return m["ticker"], parse_quotes(candles)
        with ThreadPoolExecutor(3) as pool:
            return dict(pool.map(one, markets))


# --- Signal and statistics (pure) ---------------------------------------------------------------------

def daily_signal(quotes: Dict[str, pd.DataFrame], dates: pd.DatetimeIndex) -> pd.Series:
    """Mean change in log-odds between consecutive session closes over the contracts usable at both."""
    closes = pd.DatetimeIndex(session_close_times(dates))
    changes = []
    for q in quotes.values():
        if q.empty:
            continue
        at = q.reindex(closes, method="ffill", tolerance=MAX_QUOTE_AGE)
        mid = (at["bid"] + at["ask"]) / 2
        ok = (at["ask"] - at["bid"] <= MAX_SPREAD + 1e-9) & mid.between(*MID_RANGE)
        logit = np.log(mid.where(ok) / (1 - mid.where(ok)))
        changes.append(logit.diff().to_numpy())
    if not changes:
        return pd.Series(dtype=float)
    return pd.DataFrame(np.array(changes).T, index=dates).mean(axis=1).dropna()


def rank_ic(panel: pd.DataFrame, window: str) -> dict:
    """Within-ticker rank correlation, pooled, with a date-block bootstrap interval."""
    d = panel.dropna(subset=[window])
    parts, per_ticker = [], {}
    for tk, g in d.groupby("ticker"):
        x, y = g["signal"].rank(), g[window].rank()
        if len(g) < 3 or x.std(ddof=0) == 0 or y.std(ddof=0) == 0:
            continue
        prod = (x - x.mean()) / x.std(ddof=0) * (y - y.mean()) / y.std(ddof=0)
        per_ticker[tk] = {"n": int(len(g)), "ic": float(prod.mean())}
        parts.append(pd.DataFrame({"date": g["date"], "prod": prod}))
    if not parts:
        return {"n": 0, "per_ticker": per_ticker}
    by_date = pd.concat(parts).groupby("date")["prod"].agg(["sum", "count"]).sort_index().to_numpy()
    n = len(by_date)
    rng = np.random.default_rng(SEED)
    starts = rng.integers(0, n, size=(SAMPLES, -(-n // BLOCK)))
    idx = ((starts[:, :, None] + np.arange(BLOCK)) % n).reshape(SAMPLES, -1)[:, :n]
    boot = by_date[idx].sum(axis=1)
    lo, hi = np.percentile(boot[:, 0] / boot[:, 1], [2.5, 97.5])
    return {"n": int(by_date[:, 1].sum()), "ic": float(by_date[:, 0].sum() / by_date[:, 1].sum()),
            "ci95": [float(lo), float(hi)], "per_ticker": per_ticker}


def _positive(r: dict) -> bool:
    return bool(r["n"]) and r["ci95"][0] > 0 and all(t["ic"] > 0 for t in r["per_ticker"].values())


def verdict(res: Dict[str, dict]) -> str:
    counts = res["LEAD"]["per_ticker"]
    if any(counts.get(t, {"n": 0})["n"] < MIN_DAYS_PER_TICKER for t in SERIES):
        return "INSUFFICIENT_DATA"
    if _positive(res["LEAD"]):
        return "LEADS"
    return "FOLLOWS" if _positive(res["SAME"]) or _positive(res["LAG"]) else "NO_EVIDENCE"


# --- Main ---------------------------------------------------------------------------------------------

def main():
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    closes = es.load_closes(now)
    rows = []
    for tk, series in SERIES.items():
        quotes = load_quotes(series)
        s = daily_signal(quotes, closes[tk].index)
        moved = s[s.abs() > 1e-12]
        print(f"{tk} {series}: {len(quotes)} contracts, {len(s)} sessions with quotes, {len(moved)} with a change")
        for d, v in moved.items():
            pos = closes[tk].index.get_loc(d)
            rows.append({"ticker": tk, "date": d, "signal": float(v),
                         **{w: es.car(closes, tk, pos, a, b) for w, (a, b) in WINDOWS.items()}})
    panel = pd.DataFrame(rows, columns=["ticker", "date", "signal", *WINDOWS]).astype({w: float for w in WINDOWS})
    res = {w: rank_ic(panel, w) for w in WINDOWS}
    for w, r in res.items():
        if r["n"]:
            print(f"  {w:6s} n={r['n']:3d} IC {r['ic']:+.2f} CI95 [{r['ci95'][0]:+.2f}, {r['ci95'][1]:+.2f}]  "
                  + " ".join(f"{t}:{x['ic']:+.2f} (n={x['n']})" for t, x in r["per_ticker"].items()))
    v = verdict(res)
    print(f"-> {v}")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"kalshi_lead_study_{now.date().isoformat()}.json"
    path.write_text(json.dumps({"generated_at": now.isoformat() + "Z", "verdict": v, "windows": res}, indent=2),
                    encoding="utf-8")
    print(f"Saved {path.relative_to(OUTPUT_DIR.parents[1])}")


if __name__ == "__main__":
    main()
