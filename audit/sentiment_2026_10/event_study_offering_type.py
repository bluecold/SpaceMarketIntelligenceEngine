"""Does the SEC OFFERING effect hold for at-the-market programs, or only for one-off placements? Read-only.

Splits the OFFERING episodes of event_study_sec.py by the hand labels in offering_type_labels.csv. Groups, window
and decision rule were fixed in PROJECT_CONTEXT.md (section 5, 24/12/2026) before the first run. The labels come
from reading each prospectus cover: the automatic ones of edgartools 6.7.0 (last CSV column, kept for reference)
called ASTS registered direct offerings "debt_offering" and its underwritten deals "atm".

New offerings must be labeled in the CSV first; unlabeled episodes are listed and left out.
Usage, from the repo root:
    python -m audit.sentiment_2026_10.event_study_offering_type [--source db|edgar]
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from audit.sentiment_2026_10 import event_study_sec as es
from audit.sentiment_2026_10._common import OUTPUT_DIR

LABELS_PATH = Path(__file__).with_name("offering_type_labels.csv")
PLACEMENT_LABELS = {"UNDERWRITTEN", "REGISTERED_DIRECT"}


def load_labels(path: Path = LABELS_PATH) -> Dict[str, str]:
    with open(path, encoding="utf-8", newline="") as fh:
        return {r["accession"]: r["label"] for r in csv.DictReader(fh)}


def episode_group(accessions: List[str], labels: Dict[str, str]) -> Optional[str]:
    """PLACEMENT > ATM > STOCK_PAYMENT; None when any filing of the episode is unlabeled."""
    found = {labels.get(a) for a in accessions}
    if None in found:
        return None
    if found & PLACEMENT_LABELS:
        return "PLACEMENT"
    return "ATM" if "ATM" in found else "STOCK_PAYMENT"


def difference_ci(a: np.ndarray, b: np.ndarray, samples: int = es.BOOTSTRAP_SAMPLES, seed: int = es.SEED) -> tuple:
    rng = np.random.default_rng(seed)
    d = (rng.choice(a, size=(samples, len(a))).mean(axis=1) - rng.choice(b, size=(samples, len(b))).mean(axis=1))
    return float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


def decision(atm_verdict: str, diff_ci: tuple) -> str:
    if atm_verdict not in ("INSUFFICIENT_DATA", "SUPPORTS_GATE") and diff_ci[0] > 0:
        return "EXEMPT_ATM"
    return "KEEP_GATE"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["db", "edgar"], default="edgar")
    args = ap.parse_args()
    filings = es.load_filings_edgar() if args.source == "edgar" else es.load_filings_db()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    closes = es.load_closes(now)
    labels = load_labels()

    groups: Dict[str, List[dict]] = {"ATM": [], "PLACEMENT": [], "STOCK_PAYMENT": [], "UNLABELED": []}
    for e in es.episodes(filings, closes, "OFFERING"):
        for w, (a, b) in es.WINDOWS.items():
            e[w] = es.car(closes, e["ticker"], e["pos"], a, b)
        groups[episode_group(e["accessions"], labels) or "UNLABELED"].append(e)

    report = {"generated_at": now.isoformat() + "Z", "source": args.source, "groups": {}}
    verdicts = {}
    for name, evs in groups.items():
        print(f"\n== {name}: {len(evs)} episodes")
        sums = {w: es.summarize(evs, w) for w in es.WINDOWS}
        if name in ("ATM", "PLACEMENT"):
            verdicts[name] = es.verdict(sums[es.PRIMARY])
            print(f"  verdict: {verdicts[name]}")
        for w, r in sums.items():
            if r["n"] >= 2:
                loo = " ".join(f"{t}:{es.pct(v).strip()}" for t, v in r["leave_one_ticker_out_mean"].items())
                print(f"  {w:11s} n={r['n']:3d} mean {es.pct(r['mean'])} median {es.pct(r['median'])} "
                      f"neg {100 * r['share_negative']:4.0f}%  CI95 [{es.pct(r['ci95'][0])}, {es.pct(r['ci95'][1])}]  LOO {loo}")
        for e in evs:
            print(f"    {e['ticker']} {e['date']} " + " ".join(f"{w} {es.pct(e[w])}" for w in es.WINDOWS))
        report["groups"][name] = {"windows": sums, "events": [{k: v for k, v in e.items() if k != "pos"} for e in evs]}

    x, y = (np.array([e[es.PRIMARY] for e in groups[g] if e[es.PRIMARY] is not None]) for g in ("ATM", "PLACEMENT"))
    ci = difference_ci(x, y)
    result = decision(verdicts["ATM"], ci)
    report.update({"verdicts": verdicts, "difference": {"mean": float(x.mean() - y.mean()), "ci95": ci}, "decision": result})
    print(f"\nATM - PLACEMENT {es.PRIMARY}: {es.pct(x.mean() - y.mean())} CI95 [{es.pct(ci[0])}, {es.pct(ci[1])}] -> {result}")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"event_study_offering_type_{now.date().isoformat()}.json"
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"Saved {path.relative_to(OUTPUT_DIR.parents[1])}")


if __name__ == "__main__":
    main()
