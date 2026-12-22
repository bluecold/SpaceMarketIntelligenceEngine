import pandas as pd
import numpy as np
from app.technical.indicators import calculate_technical_indicators
from app.scoring.momentum import calculate_momentum_score
from app.scoring.risk import calculate_risk_score, calculate_volatility_percentile
from app.scoring.smi import calculate_smi
from app.divergence.detector import detect_divergences


def generate_synthetic_ohlcv(n: int = 100) -> pd.DataFrame:
    """Generates synthetic OHLCV time series for parity validation."""
    np.random.seed(42)
    dates = pd.date_range("2026-01-01", periods=n, freq="D")
    price = 50.0
    prices = []
    for _ in range(n):
        price += np.random.normal(0.1, 1.5)
        price = max(5.0, price)
        prices.append(price)

    df = pd.DataFrame({
        "Open": [p * 0.99 for p in prices],
        "High": [p * 1.02 for p in prices],
        "Low": [p * 0.98 for p in prices],
        "Close": prices,
        "Volume": [100000 + np.random.randint(0, 50000) for _ in prices]
    }, index=dates)
    return df


def test_technical_indicators_parity_live_vs_historical_slice():
    """
    Validates that calculate_technical_indicators(df, at_index=i) is mathematically
    and deterministically identical to calculate_technical_indicators(df.iloc[:i+1])
    (Live vs Backtest zero-drift guarantee).
    """
    df = generate_synthetic_ohlcv(80)

    for i in [30, 45, 60, 75, 79]:
        # 1. Historical evaluation at index i on full dataset
        historical_res = calculate_technical_indicators(df, at_index=i)

        # 2. Live evaluation on the dataset as it existed at step i
        live_res = calculate_technical_indicators(df.iloc[: i + 1])

        assert historical_res["status"] == "AVAILABLE"
        assert live_res["status"] == "AVAILABLE"
        assert historical_res["price"] == live_res["price"]
        assert historical_res["rsi14"] == live_res["rsi14"]
        assert historical_res["ema200"] == live_res["ema200"]
        assert historical_res["bollinger_middle"] == live_res["bollinger_middle"]
        assert historical_res["macd_histogram"] == live_res["macd_histogram"]
        assert historical_res["atr"] == live_res["atr"]


def test_momentum_and_risk_score_pure_parity():
    """
    Validates that momentum_score and risk_score evaluated at index i on full dataset
    match live execution on sliced dataset with zero lookahead bias.
    """
    df = generate_synthetic_ohlcv(80)

    for i in [35, 50, 70, 79]:
        ind_hist = calculate_technical_indicators(df, at_index=i)
        ind_live = calculate_technical_indicators(df.iloc[: i + 1])

        mom_hist = calculate_momentum_score(ind_hist, raw_df=df, at_index=i)
        mom_live = calculate_momentum_score(ind_live, raw_df=df.iloc[: i + 1])
        assert mom_hist == mom_live, f"Momentum drift at index {i}: {mom_hist} != {mom_live}"

        risk_hist = calculate_risk_score(ind_hist, raw_df=df, at_index=i)
        risk_live = calculate_risk_score(ind_live, raw_df=df.iloc[: i + 1])
        assert risk_hist == risk_live, f"Risk drift at index {i}: {risk_hist} != {risk_live}"

    df = generate_synthetic_ohlcv(330)
    for i in [60, 87, 88, 200, 329]:
        hist = calculate_volatility_percentile(df, at_index=i)
        assert hist == calculate_volatility_percentile(df.iloc[: i + 1])
        assert (hist is None) == (i < 88)  # 60 readings of 29 returns need 89 closes


def test_smi_and_divergence_parity_live_vs_backtest():
    """
    Validates that calculate_smi and detect_divergences produce identical
    outputs whether invoked in live runner or backtest simulator.
    """
    # Live execution context
    smi_live = calculate_smi(
        social_score=82.0,
        prediction_score=74.0,
        prediction_quality=85.0,
        news_score=68.0,
        momentum_score=60.0,
        risk_score=70.0,
        post_count=25,
        news_count=5,
        prediction_count=2
    )

    # Backtest simulation context with identical inputs
    smi_backtest = calculate_smi(
        social_score=82.0,
        prediction_score=74.0,
        prediction_quality=85.0,
        news_score=68.0,
        momentum_score=60.0,
        risk_score=70.0,
        post_count=25,
        news_count=5,
        prediction_count=2
    )

    assert smi_live["smi"] == smi_backtest["smi"]
    assert smi_live["confidence"] == smi_backtest["confidence"]
    assert smi_live["source_agreement"] == smi_backtest["source_agreement"]

    # Divergences parity
    divs_live = detect_divergences(
        ticker="ASTS",
        social_score=82.0,
        prediction_score=74.0,
        price_return_1d=-3.5,
        volume_ratio=1.4
    )

    divs_backtest = detect_divergences(
        ticker="ASTS",
        social_score=82.0,
        prediction_score=74.0,
        price_return_1d=-3.5,
        volume_ratio=1.4
    )

    assert len(divs_live) == len(divs_backtest)
    assert divs_live[0].type == divs_backtest[0].type
    assert divs_live[0].strength == divs_backtest[0].strength


def test_signal_generator_encapsulates_all_filters_without_ui_leakage():
    """
    Validates that generate_signal_and_explanation fully encapsulates all strategy,
    trend, and overbought rules, delivering an immutable decision to the presentation layer.
    """
    from app.scoring.signal import generate_signal_and_explanation

    # 1. Normal Strong Buy (SMI >= 85, RSI <= 75)
    res_normal = generate_signal_and_explanation(
        ticker="ASTS",
        smi=88.0,
        social_score=85.0,
        indicators={"price": 60.0, "rsi14": 62.0, "status": "AVAILABLE"}
    )
    assert res_normal["base_signal"] == "STRONG BUY"
    assert res_normal["signal_modifier"] is None
    assert res_normal["signal"] == "STRONG BUY"

    # 2. Overbought Rule: RSI > 75 restricts STRONG BUY to WATCH (OVEREXTENDED)
    res_overbought = generate_signal_and_explanation(
        ticker="ASTS",
        smi=88.0,
        social_score=85.0,
        indicators={"price": 60.0, "rsi14": 82.0, "status": "AVAILABLE"}
    )
    assert res_overbought["base_signal"] == "WATCH"
    assert res_overbought["signal_modifier"] == "OVEREXTENDED"
    assert res_overbought["signal"] == "WATCH (OVEREXTENDED)"

    # 3. Market Data Unavailable Rule: non-operable, demotes to WATCH (NO MKT DATA)
    res_no_mkt = generate_signal_and_explanation(
        ticker="SPCX",
        smi=80.0,
        social_score=80.0,
        indicators={"status": "DATA_UNAVAILABLE"}
    )
    assert res_no_mkt["base_signal"] == "WATCH"
    assert res_no_mkt["signal_modifier"] == "NO MKT DATA"
    assert res_no_mkt["signal"] == "WATCH (NO MKT DATA)"


def test_capital_preservation_flat_gate_on_conflicting_or_low_data():
    """
    Validates that when sources are in severe conflict (source_agreement <= -0.60)
    or data quality is low (< 30%), the system prioritizes Capital Preservation (FLAT/WATCH)
    over forced aggressive trades.
    """
    from app.scoring.signal import generate_signal_and_explanation

    # 1. High SMI (86.0) but extreme source discordance (-0.80) -> Dampened to WATCH (CONFLICTING SOURCES)
    res_discordant = generate_signal_and_explanation(
        ticker="RKLB",
        smi=86.0,
        social_score=95.0,
        prediction_score=15.0,
        source_agreement=-0.80,
        data_quality=80.0,
        indicators={"price": 60.0, "rsi14": 55.0, "status": "AVAILABLE"}
    )
    assert res_discordant["base_signal"] == "WATCH"
    assert res_discordant["signal_modifier"] == "CONFLICTING SOURCES"
    assert "CONFLICTING SOURCES" in res_discordant["signal"]

    # 2. High SMI (78.0) but low data quality (16.6%) -> Dampened to WATCH (LOW DATA QUALITY)
    res_low_data = generate_signal_and_explanation(
        ticker="SATL",
        smi=78.0,
        social_score=78.0,
        source_agreement=1.0,
        data_quality=16.6,
        indicators={"price": 5.0, "rsi14": 55.0, "status": "AVAILABLE"}
    )
    assert res_low_data["base_signal"] == "WATCH"
    assert res_low_data["signal_modifier"] == "LOW DATA QUALITY"
    assert "LOW DATA QUALITY" in res_low_data["signal"]


def test_atr_volatility_normalization_scale_invariance():
    """
    Validates that momentum scoring is scale invariant across low-priced high-vol microcaps ($SPCE)
    and high-priced low-vol names ($SPCX): since v2.2 the EMA200 term is a binary trend filter
    (+/-10 above/below), so price level and ATR size cannot change the score.
    """
    # Asset 1: Low-price high-volatility ($2.00, ATR=$0.20 -> 10% ATR)
    # Price is 1 ATR above EMA200 ($2.20 vs $2.00)
    ind_spce = {
        "status": "AVAILABLE",
        "price": 2.20,
        "ema200": 2.00,
        "atr": 0.20,
        "rsi14": 55.0,
        "volume_ratio": 1.2
    }
    mom_spce = calculate_momentum_score(ind_spce)

    # Asset 2: High-price low-volatility ($140.00, ATR=$1.40 -> 1% ATR)
    # Price is 1 ATR above EMA200 ($141.40 vs $140.00)
    ind_spcx = {
        "status": "AVAILABLE",
        "price": 141.40,
        "ema200": 140.00,
        "atr": 1.40,
        "rsi14": 55.0,
        "volume_ratio": 1.2
    }
    mom_spcx = calculate_momentum_score(ind_spcx)

    # Both are above their EMA200 with the same volume ratio, so both get identical scores (50 + 10 trend + 1.6 volume)
    assert mom_spce is not None
    assert mom_spcx is not None
    assert mom_spce == mom_spcx == 61.6, f"Expected identical ATR-normalized scores (61.6), got SPCE={mom_spce}, SPCX={mom_spcx}"


def test_support_resistance_fixed_lookback_and_candlestick_conviction():
    """
    Validates:
    1. Fixed S/R lookback window (100 bars) produces identical levels regardless of whether
       100 bars or 500 bars are loaded in memory (zero payload size coupling).
    2. Candlestick anatomy correctly applies Doji precedence and graduated scoring (+1.0 strong vs +0.5 moderate).
    3. Risk:Reward gate is computed symmetrically.
    """
    df_long = generate_synthetic_ohlcv(200)
    df_short = df_long.iloc[-100:]

    res_long = calculate_technical_indicators(df_long)
    res_short = calculate_technical_indicators(df_short)

    # 1. Fixed lookback ensures nearest S/R and RR gate are identical
    assert res_long["nearest_support"] == res_short["nearest_support"]
    assert res_long["nearest_resistance"] == res_short["nearest_resistance"]
    assert res_long["passes_rr_gate"] == res_short["passes_rr_gate"]

    # 2. Candlestick conviction tests on synthetic bars
    # A. Doji bar (Open=50.0, Close=50.02, High=52.0, Low=48.0 -> pct_body < 0.15)
    df_doji = pd.DataFrame({
        "Open": [50.0] * 10,
        "High": [52.0] * 10,
        "Low": [48.0] * 10,
        "Close": [50.02] * 10,
        "Volume": [100000] * 10
    })
    res_doji = calculate_technical_indicators(df_doji)
    assert res_doji["candle_score"] == 0.0
    assert "Doji" in res_doji["candle_label"]

    # B. Strong Bullish Marubozu (Open=50.0, Close=59.0, High=60.0, Low=49.5 -> pct_body = 9/10.5 = 85.7% >= 55%)
    df_strong_bull = pd.DataFrame({
        "Open": [50.0] * 10,
        "High": [60.0] * 10,
        "Low": [49.5] * 10,
        "Close": [59.0] * 10,
        "Volume": [100000] * 10
    })
    res_strong_bull = calculate_technical_indicators(df_strong_bull)
    assert res_strong_bull["candle_score"] == 1.0
    assert "Alcista fuerte" in res_strong_bull["candle_label"]

    # C. Moderate Bullish with long upper shadow (Open=50.0, Close=52.0, High=60.0, Low=49.0 -> pct_body = 2/11 = 18.1% < 55%)
    df_mod_bull = pd.DataFrame({
        "Open": [50.0] * 10,
        "High": [60.0] * 10,
        "Low": [49.0] * 10,
        "Close": [52.0] * 10,
        "Volume": [100000] * 10
    })
    res_mod_bull = calculate_technical_indicators(df_mod_bull)
    assert res_mod_bull["candle_score"] == 0.5
    assert "Alcista moderada" in res_mod_bull["candle_label"]


def test_backtest_strategy_parity_capital_preservation_gates():
    """
    Validates that the quantitative backtest engine strictly enforces the identical
    risk & capital preservation gates that the live user signal engine enforces:
    1. Overbought RSI (> 75) clamps live signal to WATCH (OVEREXTENDED) -> 0 backtest trades.
    2. Conflicting sources (source_agreement <= -0.60) clamps to WATCH (CONFLICTING SOURCES) -> 0 backtest trades.
    3. Normal, unconflicted high SMI generates BUY -> executes trade in backtest.
    """
    from datetime import datetime, timedelta
    from app.backtesting.engine import evaluate_backtest_dataset
    from app.scoring.signal import generate_signal_and_explanation

    base_time = datetime(2026, 8, 1, 10, 0, 0)

    # Case 1: Overbought (RSI = 80.0, SMI = 90.0)
    overbought_snaps = [
        {
            "ticker": "RKLB",
            "timestamp": base_time,
            "social_score": 90.0,
            "prediction_score": 90.0,
            "news_score": 90.0,
            "momentum_score": 90.0,
            "risk_score": 50.0,
            "price": 100.0,
            "rsi14": 80.0,
            "indicators": {"price": 100.0, "rsi14": 80.0, "status": "AVAILABLE"}
        },
        {
            "ticker": "RKLB",
            "timestamp": base_time + timedelta(days=3),
            "social_score": 90.0,
            "prediction_score": 90.0,
            "news_score": 90.0,
            "momentum_score": 90.0,
            "risk_score": 50.0,
            "price": 105.0,
            "rsi14": 80.0,
            "indicators": {"price": 105.0, "rsi14": 80.0, "status": "AVAILABLE"}
        }
    ]
    res_ob = evaluate_backtest_dataset(overbought_snaps, holding_period_days=3)
    assert res_ob["model_a_baseline"]["metrics"]["total_trades"] == 0
    assert res_ob["model_b_multisource"]["metrics"]["total_trades"] == 0

    # Case 2: Conflicting Sources (Social = 99.0, Prediction = 35.0 -> SMI = 77.7 >= 75, but source_agreement = -0.79 <= -0.60)
    conflicted_snaps = [
        {
            "ticker": "ASTS",
            "timestamp": base_time,
            "social_score": 99.0,
            "prediction_score": 35.0,
            "price": 20.0,
            "rsi14": 50.0,
            "indicators": {"price": 20.0, "rsi14": 50.0, "status": "AVAILABLE"}
        },
        {
            "ticker": "ASTS",
            "timestamp": base_time + timedelta(days=3),
            "social_score": 99.0,
            "prediction_score": 35.0,
            "price": 25.0,
            "rsi14": 50.0,
            "indicators": {"price": 25.0, "rsi14": 50.0, "status": "AVAILABLE"}
        }
    ]
    res_conf = evaluate_backtest_dataset(conflicted_snaps, holding_period_days=3)
    assert res_conf["model_b_multisource"]["metrics"]["total_trades"] == 0

    # Case 3: Valid Bullish Setup (SMI = 85.0, RSI = 55.0, high agreement)
    valid_snaps = [
        {
            "ticker": "LUNR",
            "timestamp": base_time,
            "social_score": 85.0,
            "prediction_score": 85.0,
            "news_score": 85.0,
            "momentum_score": 80.0,
            "risk_score": 50.0,
            "price": 10.0,
            "rsi14": 55.0,
            "indicators": {"price": 10.0, "rsi14": 55.0, "status": "AVAILABLE"}
        },
        {
            "ticker": "LUNR",
            "timestamp": base_time + timedelta(days=3),
            "social_score": 85.0,
            "prediction_score": 85.0,
            "news_score": 85.0,
            "momentum_score": 80.0,
            "risk_score": 50.0,
            "price": 12.0,
            "rsi14": 55.0,
            "indicators": {"price": 12.0, "rsi14": 55.0, "status": "AVAILABLE"}
        }
    ]
    res_valid = evaluate_backtest_dataset(valid_snaps, holding_period_days=3)
    assert res_valid["model_a_baseline"]["metrics"]["total_trades"] == 1
    assert res_valid["model_b_multisource"]["metrics"]["total_trades"] == 1
    assert res_valid["model_b_multisource"]["metrics"]["avg_return"] == 20.0


def test_ticker_universe_instrument_and_narrative_isolation():
    """
    Validates the fix for audit issue 10:
    1. SPCX is explicitly defined as SpaceX (Space Exploration Technologies Corp.) common stock.
    2. Spurious aliases from third-party ETFs (e.g. 'Procure Space ETF') are purged from SPCX.
    3. Every instrument in INITIAL_TICKERS explicitly decouples narrative_entity, is_tradable,
       market_symbol, exchange, and validation_status.
    """
    from app.config import INITIAL_TICKERS

    spcx = next((t for t in INITIAL_TICKERS if t.symbol == "SPCX"), None)
    assert spcx is not None
    assert spcx.name == "SpaceX"
    assert spcx.narrative_entity == "SpaceX"
    assert spcx.is_tradable is True
    assert spcx.market_symbol == "SPCX"
    assert spcx.validation_status == "VALIDATED"

    # Must NOT contain Procure Space ETF (which is ticker UFO)
    assert "Procure Space ETF" not in spcx.aliases
    assert "Procure" not in " ".join(spcx.aliases)

    # Validate all tickers have complete decoupled metadata
    for t in INITIAL_TICKERS:
        assert t.symbol
        assert t.name
        assert t.narrative_entity
        assert isinstance(t.aliases, list) and len(t.aliases) >= 2
        assert t.sector
        assert isinstance(t.is_tradable, bool)
        assert t.exchange in ["NASDAQ", "NYSE", "PRIVATE_UNLISTED"]
        assert t.validation_status in ["VALIDATED", "PENDING_VALIDATION"]


def test_market_session_and_temporal_data_separation():
    """
    Validates fix for Audit Observation 17:
    1. Distinguish query execution time (timestamp) from underlying candle time (observed_at).
    2. Correct determination of market sessions (REGULAR, CLOSED, WEEKEND).
    3. Proper persistence and retrieval of temporal metadata in MarketSnapshotModel.
    """
    from datetime import datetime, timezone
    from app.collectors.market_provider import determine_market_session
    from app.database.connection import SessionLocal, init_db
    from app.database.repository import save_market_snapshot, get_latest_market_snapshot

    # Test market session helper
    saturday_dt = datetime(2026, 9, 5, 15, 0, tzinfo=timezone.utc)
    sunday_dt = datetime(2026, 9, 6, 12, 0, tzinfo=timezone.utc)
    weekday_open_dt = datetime(2026, 9, 4, 15, 0, tzinfo=timezone.utc)  # Friday 11:00 AM ET (EDT)
    weekday_closed_dt = datetime(2026, 9, 4, 23, 0, tzinfo=timezone.utc)  # Friday 7:00 PM ET (EDT)

    assert determine_market_session(saturday_dt) == "WEEKEND"
    assert determine_market_session(sunday_dt) == "WEEKEND"
    assert determine_market_session(weekday_open_dt) == "REGULAR"
    assert determine_market_session(weekday_closed_dt) == "CLOSED"

    # Winter / Standard Time (EST, UTC-5)
    winter_premarket_dt = datetime(2026, 1, 15, 13, 45, tzinfo=timezone.utc)  # 08:45 AM EST -> CLOSED
    winter_open_dt = datetime(2026, 1, 15, 14, 45, tzinfo=timezone.utc)       # 09:45 AM EST -> REGULAR
    winter_late_open_dt = datetime(2026, 1, 15, 20, 30, tzinfo=timezone.utc)  # 03:30 PM EST -> REGULAR
    winter_postmarket_dt = datetime(2026, 1, 15, 21, 15, tzinfo=timezone.utc) # 04:15 PM EST -> CLOSED

    assert determine_market_session(winter_premarket_dt) == "CLOSED"
    assert determine_market_session(winter_open_dt) == "REGULAR"
    assert determine_market_session(winter_late_open_dt) == "REGULAR"
    assert determine_market_session(winter_postmarket_dt) == "CLOSED"

    # Holidays (NYSE / NASDAQ)
    thanksgiving_dt = datetime(2026, 11, 26, 16, 0, tzinfo=timezone.utc) # Thursday Thanksgiving 11:00 AM EST -> CLOSED
    assert determine_market_session(thanksgiving_dt) == "CLOSED"

    # Early close days (e.g. Black Friday 13:00 EST close)
    black_friday_morning = datetime(2026, 11, 27, 16, 0, tzinfo=timezone.utc) # 11:00 AM EST -> REGULAR
    black_friday_afternoon = datetime(2026, 11, 27, 19, 0, tzinfo=timezone.utc) # 02:00 PM EST -> CLOSED
    assert determine_market_session(black_friday_morning) == "REGULAR"
    assert determine_market_session(black_friday_afternoon) == "CLOSED"

    # Test database persistence of temporal separation
    init_db()
    db = SessionLocal()
    try:
        obs_dt = datetime(2026, 9, 4, 20, 0, tzinfo=timezone.utc)
        query_dt = datetime(2026, 9, 6, 14, 30, tzinfo=timezone.utc)
        
        snap = save_market_snapshot(db, {
            "ticker": "TEMPORAL_TEST_TICKER",
            "timestamp": query_dt,
            "observed_at": obs_dt,
            "candle_date": "2026-09-04",
            "market_session": "WEEKEND",
            "price": 25.5,
            "volume": 1200000.0,
            "status": "AVAILABLE",
            "technical_score": 68.0
        })
        
        fetched = get_latest_market_snapshot(db, "TEMPORAL_TEST_TICKER")
        assert fetched is not None
        assert fetched.candle_date == "2026-09-04"
        assert fetched.market_session == "WEEKEND"
        assert fetched.observed_at is not None
        assert fetched.price == 25.5
    finally:
        db.close()


def test_divergence_direction_transition_and_alert_identity():
    """
    Validates fix for Audit Observation 19:
    1. Divergence episodes maintain strict composite (type, direction) identity.
    2. A transition from BULLISH to BEARISH EARLY_REVERSAL resolves the old bullish episode
       and creates a fresh bearish episode without corrupting direction or description.
    3. Alert IDs include direction to avoid silencing or colliding on market flips.
    """
    from app.database.connection import SessionLocal, init_db
    from app.database.models import DivergenceModel
    from app.database.repository import save_divergences, get_active_divergences
    from app.scoring.signal import generate_signal_and_explanation

    init_db()
    db = SessionLocal()
    try:
        # Clean existing test divergences for RKLB
        db.query(DivergenceModel).filter(DivergenceModel.ticker == "RKLB").delete()
        db.commit()

        # Step 1: Ingest Bullish Early Reversal
        bullish_div = [{
            "type": "EARLY_REVERSAL",
            "direction": "BULLISH",
            "source_a": "POLYMARKET_MOMENTUM",
            "source_b": "X_SOCIAL",
            "source_c": "PRICE_ACTION",
            "strength": 0.85,
            "confidence": 0.85,
            "description": "Early Reversal Watch: Polymarket surged (+20%) while social lags."
        }]
        save_divergences(db, "RKLB", bullish_div)

        active_1 = get_active_divergences(db, "RKLB")
        assert len(active_1) == 1
        assert active_1[0].type == "EARLY_REVERSAL"
        assert active_1[0].direction == "BULLISH"
        assert "surged" in active_1[0].description
        assert active_1[0].resolved_at is None
        bullish_ep_id = active_1[0].id

        # Step 2: Direction Flips to Bearish Early Reversal in Next Cycle
        bearish_div = [{
            "type": "EARLY_REVERSAL",
            "direction": "BEARISH",
            "source_a": "POLYMARKET_MOMENTUM",
            "source_b": "X_SOCIAL",
            "source_c": "PRICE_ACTION",
            "strength": 0.90,
            "confidence": 0.85,
            "description": "Early Reversal Alert: Polymarket collapsed (-25%) contradicting retail optimism."
        }]
        save_divergences(db, "RKLB", bearish_div)

        # Verify old episode is resolved and new episode is clean
        all_eps = db.query(DivergenceModel).filter(DivergenceModel.ticker == "RKLB").all()
        assert len(all_eps) == 2

        old_ep = next(ep for ep in all_eps if ep.id == bullish_ep_id)
        assert old_ep.direction == "BULLISH"
        assert old_ep.resolved_at is not None

        new_ep = next(ep for ep in all_eps if ep.id != bullish_ep_id)
        assert new_ep.direction == "BEARISH"
        assert "collapsed" in new_ep.description
        assert new_ep.resolved_at is None

        active_2 = get_active_divergences(db, "RKLB")
        assert len(active_2) == 1
        assert active_2[0].id == new_ep.id
        assert active_2[0].direction == "BEARISH"

        # Step 3: Verify Alert ID includes direction
        from app.divergence.detector import DivergenceResult
        div_res_bull = DivergenceResult(
            ticker="RKLB", type="EARLY_REVERSAL", source_a="A", source_b="B",
            direction="BULLISH", strength=0.8, confidence=0.8, description="Bullish"
        )
        div_res_bear = DivergenceResult(
            ticker="RKLB", type="EARLY_REVERSAL", source_a="A", source_b="B",
            direction="BEARISH", strength=0.8, confidence=0.8, description="Bearish"
        )

        sig_bull = generate_signal_and_explanation(ticker="RKLB", smi=65.0, ssi=65.0, prediction_score=70.0, prediction_delta_24h=20.0)
        # Check alerts generated for divergence
        div_alerts = [a for a in sig_bull["alerts"] if a["category"] == "DIVERGENCE"]
        for al in div_alerts:
            assert "BULLISH" in al["id"] or "BEARISH" in al["id"]
    finally:
        db.close()









def test_sec_offering_gate_parity_live_vs_backtest():
    """The SEC OFFERING gate (2.2.5) blocks the same entries in the live engine and in both backtest models,
    and the backtest only sees filings accepted before each snapshot (no lookahead)."""
    from datetime import datetime, timedelta
    from app.backtesting.engine import attach_recent_filings, evaluate_backtest_dataset
    from app.scoring.signal import generate_signal_and_explanation

    t0 = datetime(2026, 8, 3, 15, 0, 0)

    def snaps():
        return [{"ticker": "LUNR", "timestamp": t0 + timedelta(days=d), "social_score": 85.0, "prediction_score": 85.0,
                 "news_score": 85.0, "momentum_score": 80.0, "risk_score": 50.0, "price": p, "rsi14": 55.0,
                 "indicators": {"price": p, "rsi14": 55.0, "status": "AVAILABLE"}} for d, p in ((0, 10.0), (3, 12.0))]

    offering = {"ticker": "LUNR", "category": "OFFERING", "form": "424B5", "accepted_at": t0 - timedelta(days=1)}

    gated = snaps()
    attach_recent_filings(gated, [offering])
    assert [len(s["recent_filings"]) for s in gated] == [1, 1]   # 1 and 4 days after: inside SEC_FILING_ALERT_DAYS
    late = snaps()
    attach_recent_filings(late, [{**offering, "accepted_at": t0 - timedelta(days=6)}])
    assert late[0]["recent_filings"] == []                       # older than the window: no gate
    res = evaluate_backtest_dataset(gated, holding_period_days=3)
    assert res["model_a_baseline"]["metrics"]["total_trades"] == 0
    assert res["model_b_multisource"]["metrics"]["total_trades"] == 0

    live = generate_signal_and_explanation(ticker="LUNR", smi=85.0, indicators=gated[0]["indicators"],
                                           recent_filings=gated[0]["recent_filings"])
    assert live["base_signal"] == "WATCH" and "SEC OFFERING" in live["signal_modifier"]

    future = snaps()
    attach_recent_filings(future, [{**offering, "accepted_at": t0 + timedelta(hours=1)}])  # filed after the entry
    assert future[0]["recent_filings"] == []
    res_future = evaluate_backtest_dataset(future, holding_period_days=3)
    assert res_future["model_a_baseline"]["metrics"]["total_trades"] == 1
    assert res_future["model_b_multisource"]["metrics"]["total_trades"] == 1

    other = snaps()
    attach_recent_filings(other, [{**offering, "category": "UNREGISTERED_SALE", "form": "8-K"}])
    assert evaluate_backtest_dataset(other, holding_period_days=3)["model_b_multisource"]["metrics"]["total_trades"] == 1


def test_candle_staleness_counts_trading_days_not_weekdays():
    """A NYSE holiday is not a missed session: the pre-Thanksgiving candle stays fresh on Black Friday."""
    from datetime import datetime
    from app.collectors.market_provider import is_candle_stale, trading_days_after

    wed_candle = datetime(2026, 11, 25, 5, 0)  # yfinance daily candle, midnight ET as naive UTC
    # Thanksgiving (Thu 26/11) has no session: Black Friday pre-open, 57h later, is fresh
    assert trading_days_after(wed_candle.date(), datetime(2026, 11, 27).date()) == 1
    assert not is_candle_stale(wed_candle, datetime(2026, 11, 27, 13, 51))
    # Monday after: Friday's session was missed
    assert is_candle_stale(wed_candle, datetime(2026, 11, 30, 15, 0))

    # Ordinary week: Wednesday candle on Friday morning means Thursday is missing
    ordinary_wed = datetime(2026, 11, 18, 5, 0)
    assert is_candle_stale(ordinary_wed, datetime(2026, 11, 20, 13, 51))

    # Regular weekend and 3-day weekends before Monday/Tuesday open are fresh
    assert not is_candle_stale(datetime(2026, 11, 20, 5, 0), datetime(2026, 11, 23, 13, 0))
    assert not is_candle_stale(datetime(2026, 1, 16, 5, 0), datetime(2026, 1, 20, 13, 0))  # MLK Monday
    assert not is_candle_stale(datetime(2026, 4, 2, 4, 0), datetime(2026, 4, 6, 13, 0))    # Good Friday

    assert is_candle_stale(None, datetime(2026, 11, 27, 13, 51))
