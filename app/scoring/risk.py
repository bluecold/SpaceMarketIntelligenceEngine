from typing import Dict, Any, Optional
import pandas as pd
import numpy as np

from app.config import settings


def calculate_risk_score(
    indicators: Dict[str, Any],
    raw_df: Optional[pd.DataFrame] = None,
    at_index: Optional[int] = None
) -> Optional[float]:
    """
    Computes Risk Score (0 to 100, where higher = safer/lower risk, lower = extreme risk/volatility).
    Evaluates ATR normalized by price, 30-day volatility, and rolling drawdown.
    Supports `at_index` slicing for historical backtesting parity without lookahead bias.
    """
    if indicators.get("status") != "AVAILABLE" or indicators.get("price") is None:
        return None

    price = indicators.get("price", 1.0)
    atr = indicators.get("atr", 0.0)

    # Base baseline risk score (50 = moderate risk)
    safety_score = 50.0

    # 1. Normalized ATR (ATR / Price)
    if price > 0 and atr is not None:
        atr_pct = (atr / price) * 100.0
        # Calibrated for high-beta aerospace growth stocks (normal space daily range: 3.0% - 7.0%)
        if atr_pct > 10.0:
            safety_score -= 20.0
        elif atr_pct > 7.0:
            safety_score -= 10.0
        elif atr_pct < 3.0:
            safety_score += 15.0

    # 2. Historical 30-day Volatility & Drawdown
    if raw_df is not None:
        df_slice = raw_df.iloc[: at_index + 1] if at_index is not None else raw_df
        if len(df_slice) >= 30:
            close = df_slice['Close'].tail(30)
            daily_returns = close.pct_change().dropna()
            ann_vol = daily_returns.std() * np.sqrt(252) * 100.0
            
            # Volatility assessment (calibrated for space tech beta: normal regime 40% - 75%)
            if ann_vol > 105.0:
                safety_score -= 20.0
            elif ann_vol > 75.0:
                safety_score -= 10.0
            elif ann_vol < 40.0:
                safety_score += 15.0

            # Drawdown assessment from 30d high (calibrated for space tech pullbacks: severe crash > 35%)
            max_30d = close.max()
            current = close.iloc[-1]
            drawdown_pct = ((max_30d - current) / max_30d) * 100.0
            if drawdown_pct > 35.0:
                safety_score -= 15.0

    return round(float(np.clip(safety_score, 0.0, 100.0)), 1)


def calculate_volatility_percentile(
    raw_df: Optional[pd.DataFrame],
    at_index: Optional[int] = None
) -> Optional[float]:
    """
    Where the ticker's current 30-day volatility sits inside its own past year (0 to 100, 100 = its most volatile).

    Drives the HIGH RISK modifier. The absolute risk score answers "is this stock risky?" (nearly always yes in
    this sector); this one answers "is it riskier than usual for this stock?". None until there are
    HIGH_RISK_MIN_HISTORY readings. Supports `at_index` for backtest parity without lookahead.
    """
    if raw_df is None or "Close" not in raw_df:
        return None
    close = (raw_df.iloc[: at_index + 1] if at_index is not None else raw_df)["Close"].tail(252)
    # 29 returns = the 30 closes calculate_risk_score uses for its volatility component
    vol = close.pct_change().rolling(29).std().dropna()
    if len(vol) < settings.HIGH_RISK_MIN_HISTORY:
        return None
    return round(float((vol <= vol.iloc[-1]).mean() * 100.0), 1)
