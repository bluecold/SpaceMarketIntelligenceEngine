"""
What would the News Score be if every event counted once, however many articles cover it? Offline replay on the
stored headlines; nothing in the app uses this grouping.

Today only near-identical headlines are merged (`normalize_headline_for_dedup`), so one deal covered by 30 outlets
weighs 30 times in the polarity mean, and an article published two days later refreshes the event.

Variant measured (fixed before looking at returns):
  - opinionated headlines of a ticker belong to the same event when their content words overlap: at least
    MIN_SHARED words in common and MIN_OVERLAP of the shorter headline. Company names, publishers, price-move words
    and filler do not count. Each headline is compared with the FIRST headline of the event, so events do not chain;
  - an event is one item: weighted mean sentiment, highest importance and relevance, dated at its first headline;
  - everything else is the live `calculate_news_score`.

Reports the compression, how much the News Score and the SMI would move, how much of today's weight comes from
follow-up articles, and the 1- and 3-session IC of both versions. The IC is descriptive: this window motivated the
variant, so it cannot validate it (rule 4 of PROJECT_CONTEXT, section 5).

    python -m audit.sentiment_2026_10.event_grouping_study [--min-rules-version 2.2.1] [--show 15]

Read-only on the database. --show prints the largest events for a manual check of the merges.
"""
import argparse
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import numpy as np
import yfinance as yf

from audit.sentiment_2026_10._common import OUTPUT_DIR, TICKERS, connect_readonly
from audit.sentiment_2026_10._ic_stats import (
    build_panel, complete_bars, evaluate_ic, excess_forward_return, format_result, session_close_times,
)
from app.config import INITIAL_TICKERS, settings
from app.sentiment.weighting import (
    calculate_news_score, calculate_recency_weight, is_price_recap_headline, normalize_headline_for_dedup,
)

MIN_SHARED, MIN_OVERLAP = 3, 0.5
IMPORTANCE = {"CRITICAL": 2.0, "HIGH": 1.5}
FILLER = set("""a an the and or but of on in at to for from with by as is are was be been it its this that these those
after before amid over under into out up down off than then more most just now today why what how here heres s t could
can will would should may might has have had do does did not no new still about vs versus you your i we they he she
stock stocks share shares price market investors investor analyst analysts wall street buy sell hold nasdaq nyse inc
corp space company week month year day monday tuesday wednesday thursday friday
soar soars soared soaring surge surges surged surging jump jumps jumped jumping rise rises rose rising climb climbs
gain gains rally rallies rocket rockets skyrocket skyrockets fall falls fell falling drop drops dropped dropping
sink sinks slide slides slip slips plunge plunges tumble tumbles crash pop pops popped move moves
amp quot""".split())
COMPANY = {w for t in INITIAL_TICKERS for a in [t.symbol, t.name, *t.aliases] for w in re.findall(r"[a-z0-9]+", a.lower())}


def content_words(title: str) -> frozenset:
    return frozenset(w for w in normalize_headline_for_dedup(title).split()
                     if len(w) > 1 and w not in FILLER and w not in COMPANY)


def same_event(a: frozenset, b: frozenset, min_shared: int = MIN_SHARED, min_overlap: float = MIN_OVERLAP) -> bool:
    shared = len(a & b)
    return shared >= min_shared and shared >= min_overlap * min(len(a), len(b))


def opinions(items):
    """The headlines that carry direction in calculate_news_score, one per syndicated title."""
    best = {}
    for x in items:
        if (x.relevance_score or 0) < settings.NEWS_MIN_RELEVANCE:
            continue
        key = normalize_headline_for_dedup(x.title)
        if key not in best or (x.sentiment_confidence or 0, x.published_at) > (best[key].sentiment_confidence or 0, best[key].published_at):
            best[key] = x
    return [x for x in best.values() if x.sentiment_label in ("BULLISH", "BEARISH")
            and (x.catalyst or not is_price_recap_headline(x.title))]


def group(items, same=same_event):
    events = []
    for x in sorted(items, key=lambda i: i.published_at):
        home = next((e for e in events if same(e[0].words, x.words)), None)
        if home is None:
            events.append([x])
        else:
            home.append(x)
    return events


def weight(x, now):
    return ((x.relevance_score or 1.0) * (x.sentiment_confidence or 1.0) * IMPORTANCE.get(x.catalyst_importance, 1.0)
            * calculate_recency_weight(x.published_at, reference_now=now, half_life_hours=settings.NEWS_HALF_LIFE_HOURS))


def collapse(event, n):
    w = [(x.sentiment_confidence or 1.0) * (x.relevance_score or 1.0) for x in event]
    score = sum(x.sentiment_score * k for x, k in zip(event, w)) / sum(w)
    return SimpleNamespace(
        title=f"event {n}", catalyst="EVENT", sentiment_score=score, sentiment_label="BULLISH" if score >= 0 else "BEARISH",
        sentiment_confidence=max(x.sentiment_confidence or 1.0 for x in event),
        relevance_score=max(x.relevance_score or 1.0 for x in event),
        catalyst_importance=max((x.catalyst_importance for x in event), key=lambda i: IMPORTANCE.get(i, 1.0)),
        published_at=event[0].published_at)


def version_tuple(v):
    return tuple(int(p) for p in re.findall(r"\d+", v or "0"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-rules-version", default="2.2.1")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--min-shared", type=int, default=MIN_SHARED, help="sensitivity check: words in common")
    ap.add_argument("--min-overlap", type=float, default=MIN_OVERLAP, help="sensitivity check: share of the shorter headline")
    args = ap.parse_args()
    same = lambda a, b: same_event(a, b, args.min_shared, args.min_overlap)
    con = connect_readonly()
    ts = datetime.fromisoformat
    news = defaultdict(list)
    cols = ("ticker", "title", "published_at", "collected_at", "sentiment_score", "sentiment_label", "sentiment_confidence",
            "relevance_score", "catalyst", "catalyst_importance")
    for row in con.execute(f"select {', '.join(cols)} from news_items"):
        x = SimpleNamespace(**dict(zip(cols, row)))
        x.published_at, x.collected_at, x.words = ts(x.published_at), ts(x.collected_at), content_words(x.title)
        news[x.ticker].append(x)

    obs, follow = [], defaultdict(list)
    for tk, t, smi, weights, rules in con.execute(
            "select ticker, timestamp, smi, effective_weights, rules_version from ssi_snapshots "
            "where smi is not null and data_source != 'MOCK' order by timestamp"):
        if version_tuple(rules) < version_tuple(args.min_rules_version):
            continue
        now = ts(t)
        window = [x for x in news[tk] if x.collected_at <= now and x.published_at >= now - timedelta(days=settings.NEWS_LOOKBACK_DAYS)]
        ops = opinions(window)
        if not ops:
            continue
        events = group(ops, same)
        cur = calculate_news_score(ops, analysis_timestamp=now)["news_score"]
        new = calculate_news_score([collapse(e, i) for i, e in enumerate(events)], analysis_timestamp=now)["news_score"]
        if cur is None or new is None:
            continue
        total = sum(weight(x, now) for x in ops)
        late = sum(weight(x, now) for e in events for x in e[1:] if x.published_at - e[0].published_at > timedelta(hours=24))
        follow[tk].append((len(ops), len(events), late / total if total else 0.0, max(sum(weight(x, now) for x in e) for e in events) / total))
        w = json.loads(weights).get("news", 0.0) if weights else 0.0
        obs.append({"ticker": tk, "ts": now, "current": cur, "grouped": new, "dsmi": (new - cur) * w})

    print(f"snapshots with opinionated news: {len(obs)} (rules >= {args.min_rules_version})")
    for tk in TICKERS:
        o = [x for x in obs if x["ticker"] == tk]
        if not o:
            continue
        f = np.array(follow[tk])
        d = np.array([x["grouped"] - x["current"] for x in o])
        s = np.array([x["dsmi"] for x in o])
        side = np.mean([(x["current"] - 50) * (x["grouped"] - 50) < 0 for x in o])
        print(f"  {tk}: n={len(o):4d} headlines->events {f[:, 0].mean():.1f}->{f[:, 1].mean():.1f} | biggest event {f[:, 3].mean():.0%} "
              f"of weight | follow-ups >24h {f[:, 2].mean():.1%} | News diff mean {d.mean():+.1f} |abs| {np.abs(d).mean():.1f} "
              f"p95 {np.percentile(np.abs(d), 95):.1f} | SMI |abs| {np.abs(s).mean():.1f} >1pt {np.mean(np.abs(s) > 1):.0%} | flips side {side:.0%}")

    if args.show:
        for tk in TICKERS:
            ev = sorted(group([x for x in opinions(news[tk]) if x.published_at >= datetime(2026, 11, 20)], same), key=len, reverse=True)
            for e in [e for e in ev if len(e) > 1][:args.show]:
                print(f"\n[{tk}] {len(e)} headlines, {e[0].published_at:%d/%m} to {e[-1].published_at:%d/%m}")
                for x in e[:8]:
                    print("   ", x.title[:130])

    now_utc = datetime.now(timezone.utc)
    closes = {}
    for tk in TICKERS:
        c = yf.Ticker(tk).history(period="6mo", interval="1d")["Close"].dropna()
        c.index = c.index.tz_localize(None)
        closes[tk] = complete_bars(c, now_utc)
    times = {tk: session_close_times(c.index) for tk, c in closes.items()}
    verdicts = {}
    print("\nIC against excess forward return (descriptive, same window that motivated the variant):")
    for h in (1, 3):
        rows = []
        for x in obs:
            fr = excess_forward_return(closes, x["ticker"], x["ts"], h, close_times=times)
            if fr:
                rows.append({**x, "date": fr["entry_date"], "entry_date": fr["entry_date"], "ret": fr["excess"]})
        for k in ("current", "grouped"):
            r = evaluate_ic(build_panel(rows, k), k, h)
            verdicts[f"{k}_{h}d"] = r.as_dict()
            print("  " + format_result(r))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"event_grouping_{now_utc:%Y%m%d}_s{args.min_shared}_o{args.min_overlap:g}.json"
    path.write_text(json.dumps({"snapshots": len(obs), "ic": verdicts}, indent=2, default=str), encoding="utf-8")
    print(f"written to {path}")


if __name__ == "__main__":
    main()
