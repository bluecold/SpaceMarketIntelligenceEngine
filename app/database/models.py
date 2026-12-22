from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Text, Boolean, ForeignKey, Index, UniqueConstraint, text
)
from sqlalchemy.orm import relationship
from app.database.connection import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TickerModel(Base):
    __tablename__ = "tickers"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(10), unique=True, index=True, nullable=False)
    name = Column(String(100), nullable=False)
    sector = Column(String(100), default="Space Technology")
    is_active = Column(Boolean, default=True)
    is_private_or_test = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utc_now)

    social_posts = relationship("SocialPostModel", back_populates="ticker_rel")
    news_items = relationship("NewsItemModel", back_populates="ticker_rel")
    ssi_snapshots = relationship("SSISnapshotModel", back_populates="ticker_rel")


class SocialPostModel(Base):
    __tablename__ = "social_posts"
    __table_args__ = (
        UniqueConstraint("tweet_id", "ticker", name="uq_social_posts_tweet_ticker"),
    )

    id = Column(Integer, primary_key=True, index=True)
    tweet_id = Column(String(64), index=True, nullable=False)
    ticker = Column(String(10), ForeignKey("tickers.symbol"), index=True, nullable=False)
    username = Column(String(100), nullable=False)
    text = Column(Text, nullable=False)
    url = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False, index=True)
    collected_at = Column(DateTime, default=utc_now)

    # Metrics
    likes = Column(Integer, default=0)
    reposts = Column(Integer, default=0)
    replies = Column(Integer, default=0)
    views = Column(Integer, default=0)

    # Derived NLP & Scoring fields
    sentiment_score = Column(Float, nullable=False)  # -1.0 to +1.0
    sentiment_label = Column(String(20), nullable=False)  # BULLISH, BEARISH, NEUTRAL
    sentiment_confidence = Column(Float, default=1.0)  # 0.0 to 1.0
    sentiment_model = Column(String(80), nullable=True)  # Model that produced the label (NULL = before it was tracked)
    relevance_score = Column(Float, default=1.0)  # 0.0 to 1.0
    engagement_score = Column(Float, default=0.0)
    recency_weight = Column(Float, default=1.0)
    
    catalyst = Column(String(50), nullable=True)
    catalyst_direction = Column(String(20), nullable=True)
    catalyst_importance = Column(String(20), default="MEDIUM")  # LOW, MEDIUM, HIGH, CRITICAL

    # Data Provenance: "LIVE", "MOCK", "TWIKIT"
    source = Column(String(20), default="LIVE", index=True)
    lang = Column(String(10), nullable=True)  # Language detected by X; NULL for posts collected before it was stored

    ticker_rel = relationship("TickerModel", back_populates="social_posts")


class NewsItemModel(Base):
    __tablename__ = "news_items"
    __table_args__ = (
        UniqueConstraint("url", "ticker", name="uq_news_items_url_ticker"),
    )

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(10), ForeignKey("tickers.symbol"), index=True, nullable=False)
    title = Column(String(255), nullable=False)
    summary = Column(Text, nullable=True)
    source = Column(String(100), nullable=True)
    url = Column(String(500), index=True, nullable=False)
    published_at = Column(DateTime, nullable=False, index=True)
    collected_at = Column(DateTime, default=utc_now)

    sentiment_score = Column(Float, default=0.0)  # -1.0 to +1.0
    sentiment_label = Column(String(20), default="NEUTRAL")
    sentiment_confidence = Column(Float, default=1.0)
    relevance_score = Column(Float, default=1.0)
    catalyst = Column(String(50), nullable=True)
    catalyst_direction = Column(String(20), nullable=True)
    catalyst_importance = Column(String(20), default="MEDIUM")

    ticker_rel = relationship("TickerModel", back_populates="news_items")


class PredictionMarketModel(Base):
    __tablename__ = "prediction_markets"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String(128), unique=True, index=True, nullable=False)
    ticker = Column(String(10), ForeignKey("tickers.symbol"), index=True, nullable=True)  # Null if broad sector event
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), default="SPACE")
    status = Column(String(20), default="ACTIVE")  # ACTIVE, CLOSED, RESOLVED
    created_at = Column(DateTime, default=utc_now)
    end_date = Column(DateTime, nullable=True)
    resolution_date = Column(DateTime, nullable=True)
    
    yes_probability = Column(Float, nullable=False)  # 0.0 to 1.0
    no_probability = Column(Float, nullable=False)   # 0.0 to 1.0
    volume = Column(Float, default=0.0)             # USD Volume
    liquidity = Column(Float, default=0.0)          # USD Liquidity
    spread = Column(Float, default=0.0)             # Bid-Ask spread
    quality_score = Column(Float, default=50.0)     # 0 to 100
    event_key = Column(String(100), nullable=True, index=True) # e.g. "spacex_starship_orbital_success"
    clob_token_id = Column(String(128), nullable=True, index=True) # 256-bit asset token ID for CLOB prices-history
    condition_id = Column(String(128), nullable=True) # Polymarket condition ID
    polarity = Column(Integer, default=1) # +1 = Bullish when YES occurs, -1 = Bearish when YES occurs
    baseline_probability = Column(Float, nullable=True, default=None) # Prior baseline probability anchor
    
    url = Column(String(500), nullable=True)
    source = Column(String(20), default="LIVE", index=True) # "LIVE", "MOCK", "GAMMA_LIVE"
    collected_at = Column(DateTime, default=utc_now, index=True)

    snapshots = relationship("PredictionMarketSnapshotModel", back_populates="market_rel", cascade="all, delete-orphan")


class PredictionMarketSnapshotModel(Base):
    __tablename__ = "prediction_market_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    market_id = Column(Integer, ForeignKey("prediction_markets.id", ondelete="CASCADE"), index=True, nullable=False)
    timestamp = Column(DateTime, default=utc_now, index=True)
    
    yes_probability = Column(Float, nullable=False)
    no_probability = Column(Float, nullable=False)
    volume = Column(Float, default=0.0)
    liquidity = Column(Float, default=0.0)
    spread = Column(Float, default=0.0)
    quality_score = Column(Float, default=50.0)
    
    probability_change_1h = Column(Float, default=0.0)
    probability_change_6h = Column(Float, default=0.0)
    probability_change_24h = Column(Float, default=0.0)

    market_rel = relationship("PredictionMarketModel", back_populates="snapshots")


class PredictionMarketEventModel(Base):
    __tablename__ = "prediction_market_events"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String(128), unique=True, index=True, nullable=False)
    event_title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    probability = Column(Float, default=0.5)
    company_mappings = Column(Text, nullable=True)  # JSON string: {"ASTS": 0.20, "RKLB": 0.30, ...}
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)


class DivergenceModel(Base):
    __tablename__ = "divergences"

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(10), ForeignKey("tickers.symbol"), index=True, nullable=False)
    timestamp = Column(DateTime, default=utc_now, index=True)
    last_seen = Column(DateTime, default=utc_now)
    
    type = Column(String(50), nullable=False)  # BULLISH_DIVERGENCE, BEARISH_DIVERGENCE, BULLISH_CONFIRMATION, BEARISH_CONFIRMATION, EARLY_REVERSAL
    source_a = Column(String(30), nullable=False)  # e.g., "X_SOCIAL"
    source_b = Column(String(30), nullable=False)  # e.g., "POLYMARKET"
    source_c = Column(String(30), nullable=True)   # e.g., "PRICE"
    direction = Column(String(20), nullable=False) # "BULLISH", "BEARISH", "NEUTRAL"
    strength = Column(Float, default=1.0)          # 0.0 to 1.0
    confidence = Column(Float, default=0.5)        # 0.0 to 1.0
    description = Column(Text, nullable=False)
    resolved_at = Column(DateTime, nullable=True)


class MarketSnapshotModel(Base):
    __tablename__ = "market_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(10), index=True, nullable=False)
    timestamp = Column(DateTime, default=utc_now, index=True)
    observed_at = Column(DateTime, nullable=True, index=True)
    candle_date = Column(String(20), nullable=True)
    market_session = Column(String(20), nullable=True)  # REGULAR, CLOSED, WEEKEND
    price = Column(Float, nullable=True)
    volume = Column(Float, nullable=True)
    market_status = Column(String(30), default="AVAILABLE")  # AVAILABLE, DATA_UNAVAILABLE, ERROR

    # Indicators
    ema200 = Column(Float, nullable=True)
    rsi14 = Column(Float, nullable=True)
    bollinger_upper = Column(Float, nullable=True)
    bollinger_middle = Column(Float, nullable=True)
    bollinger_lower = Column(Float, nullable=True)
    macd_line = Column(Float, nullable=True)
    macd_signal = Column(Float, nullable=True)
    macd_histogram = Column(Float, nullable=True)
    volume_ma20 = Column(Float, nullable=True)
    volume_ratio = Column(Float, nullable=True)
    atr = Column(Float, nullable=True)

    technical_score = Column(Float, nullable=True)  # 0 to 40


class DailyBarModel(Base):
    """Daily OHLCV bar per ticker, for the price chart only. Scoring never reads this table."""
    __tablename__ = "daily_bars"
    __table_args__ = (UniqueConstraint("ticker", "date", name="uq_daily_bars_ticker_date"),)

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(10), index=True, nullable=False)
    date = Column(String(10), index=True, nullable=False)  # Session date, YYYY-MM-DD
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, nullable=True)
    updated_at = Column(DateTime, default=utc_now)


class SSISnapshotModel(Base):
    __tablename__ = "ssi_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(10), ForeignKey("tickers.symbol"), index=True, nullable=False)
    timestamp = Column(DateTime, default=utc_now, index=True)

    # Individual Pillar Scores (0 - 100)
    social_score = Column(Float, nullable=True)        # Pure Social SSI (nullable when N=0)
    prediction_score = Column(Float, nullable=True)    # PMS Score
    news_score = Column(Float, nullable=True)          # News Score
    momentum_score = Column(Float, nullable=True)      # Momentum Score
    fundamental_score = Column(Float, nullable=True)   # Fundamental Score
    risk_score = Column(Float, nullable=True)          # Risk Score
    technical_score = Column(Float, nullable=True)     # Technical Score (out of 40)
    
    # Composite Indices (0 - 100)
    ssi = Column(Float, nullable=True)                 # Social Sentiment Index (nullable when N=0)
    smi = Column(Float, nullable=True)                 # Space Market Intelligence Index
    
    ssi_momentum_1d = Column(Float, default=0.0)
    ssi_momentum_3d = Column(Float, default=0.0)
    ssi_momentum_5d = Column(Float, default=0.0)

    signal = Column(String(100), nullable=False)       # Full signal e.g. "WATCH (OVEREXTENDED)"
    base_signal = Column(String(30), nullable=True, index=True) # Canonical enum e.g. "WATCH"
    signal_modifier = Column(String(120), nullable=True) # Modifier e.g. "OVEREXTENDED"
    confidence = Column(Float, nullable=False)        # 0 to 100 %
    data_completeness = Column(Float, nullable=False) # 0 to 100 %
    data_quality = Column(Float, default=100.0)       # 0 to 100 %
    prediction_quality = Column(Float, default=50.0)  # 0 to 100 %
    
    post_count = Column(Integer, nullable=True)       # Effective social post sample count (deduped & author-bounded)
    raw_post_count = Column(Integer, nullable=True)   # Total raw social posts fetched
    relevant_post_count = Column(Integer, nullable=True) # Posts passing relevance threshold
    unique_post_count = Column(Integer, nullable=True) # Unique posts after text deduplication
    author_count = Column(Integer, nullable=True)     # Distinct authors count
    social_polarity_raw = Column(Float, nullable=True)  # Opinion-only X polarity (0-100) before baseline centering
    social_baseline = Column(Float, nullable=True)      # Ticker's trailing X polarity norm (0-100) subtracted from the SSI
    mention_volume_ratio = Column(Float, nullable=True) # Unique relevant posts vs the ticker's normal daily rate
    social_coverage_complete = Column(Boolean, nullable=True)  # False: X paging hit its cap/rate limit, window is partial
    volatility_percentile = Column(Float, nullable=True)  # 30-day volatility vs the ticker's own past year (0-100)
    next_earnings_date = Column(String(10), nullable=True)  # YYYY-MM-DD known at snapshot time, to flag earnings days when measuring
    news_count = Column(Integer, nullable=True)       # News articles count
    prediction_count = Column(Integer, nullable=True) # Prediction markets count
    
    # Data Provenance and Integrity Governance
    data_source = Column(String(30), default="LIVE", index=True)         # "LIVE", "DEGRADED", "MOCK"
    social_source = Column(String(20), default="LIVE")                   # "LIVE", "MOCK", "EXCLUDED", "ERROR", "DISABLED" (X_PROVIDER=off)
    prediction_source = Column(String(20), default="LIVE")               # "LIVE", "MOCK", "EXCLUDED"
    news_source = Column(String(20), default="LIVE")                     # "LIVE", "EXCLUDED"
    market_source = Column(String(20), default="LIVE")                   # "LIVE", "DEGRADED"

    price = Column(Float, nullable=True)
    volume = Column(Float, nullable=True)
    rsi14 = Column(Float, nullable=True)
    market_status = Column(String(30), default="AVAILABLE")
    
    # Fundamental Context & Governance
    runway_months = Column(Float, nullable=True)
    fundamentals_data = Column(Text, nullable=True)     # JSON serialized fundamental financial metrics
    effective_weights = Column(Text, nullable=True)     # JSON serialized effective weights applied to SMI
    rules_version = Column(String(20), default="2.0.0") # Version of scoring matrix & rules

    explanation = Column(Text, nullable=True)

    ticker_rel = relationship("TickerModel", back_populates="ssi_snapshots")


class JobRunModel(Base):
    __tablename__ = "job_runs"
    __table_args__ = (
        Index(
            "uq_job_runs_single_running",
            "job_name",
            "status",
            unique=True,
            sqlite_where=text("status = 'RUNNING'"),
            postgresql_where=text("status = 'RUNNING'")
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    job_name = Column(String(100), nullable=False, index=True)
    started_at = Column(DateTime, default=utc_now)
    heartbeat_at = Column(DateTime, default=utc_now, index=True)
    finished_at = Column(DateTime, nullable=True)
    status = Column(String(20), nullable=False)  # SUCCESS, ERROR, RUNNING
    source = Column(String(50), default="API", index=True)  # API, CLI, SCHEDULER
    records_processed = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)


class AlertModel(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(String(100), index=True, nullable=False)
    ticker = Column(String(10), ForeignKey("tickers.symbol"), index=True, nullable=False)
    type = Column(String(50), nullable=False, index=True)
    category = Column(String(30), default="SIGNAL")  # SIGNAL, CATALYST, DIVERGENCE, SYSTEM
    level = Column(String(20), default="INFO")       # CRITICAL, HIGH, MEDIUM, WARNING, INFO
    message = Column(Text, nullable=False)
    data_source = Column(String(20), default="LIVE", index=True) # "LIVE", "DEGRADED", "MOCK"
    timestamp = Column(DateTime, default=utc_now, index=True)
    last_seen = Column(DateTime, default=utc_now)
    resolved_at = Column(DateTime, nullable=True)



class SecFilingModel(Base):
    """EDGAR filings tracked by the dilution monitor (offerings, shelves, financing 8-Ks). Informational only."""
    __tablename__ = "sec_filings"
    __table_args__ = (
        UniqueConstraint("ticker", "accession_number", name="uq_sec_filings_ticker_accession"),
    )

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(10), index=True, nullable=False)
    cik = Column(String(10), nullable=False)
    accession_number = Column(String(25), nullable=False)
    form = Column(String(20), nullable=False, index=True)
    items = Column(String(100), nullable=True)           # 8-K item codes, e.g. "1.01,2.03,3.02"
    category = Column(String(30), nullable=False, index=True)
    filed_date = Column(String(10), nullable=False)      # YYYY-MM-DD
    accepted_at = Column(DateTime, nullable=True, index=True)
    primary_document = Column(String(200), nullable=True)
    description = Column(String(300), nullable=True)
    url = Column(String(500), nullable=True)
    source = Column(String(20), default="LIVE", index=True)  # "LIVE", "MOCK"
    collected_at = Column(DateTime, default=utc_now)


class LaunchModel(Base):
    """Launch calendar (Launch Library 2), one row per ticker and launch with its latest known date. Informational only."""
    __tablename__ = "launches"
    __table_args__ = (UniqueConstraint("ticker", "launch_id", name="uq_launches_ticker_launch"),)

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(10), index=True, nullable=False)
    launch_id = Column(String(40), index=True, nullable=False)
    name = Column(String(300), nullable=False)
    provider = Column(String(120), nullable=True)
    vehicle = Column(String(120), nullable=True)
    status = Column(String(30), nullable=True)           # LL2 abbreviation: Go, TBC, TBD, Success, Failure...
    net = Column(DateTime, index=True, nullable=False)   # UTC; the end of the period for coarse precisions
    net_precision = Column(String(30), nullable=True)
    first_seen = Column(DateTime, default=utc_now)
    last_seen = Column(DateTime, default=utc_now, index=True)


class LaunchChangeModel(Base):
    """Every change of date, precision or status of a stored launch. LL2 only serves the current date, so this
    history starts with the first fetch and cannot be rebuilt later."""
    __tablename__ = "launch_changes"

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(10), index=True, nullable=False)
    launch_id = Column(String(40), index=True, nullable=False)
    name = Column(String(300), nullable=False)
    old_net = Column(DateTime, nullable=False)
    new_net = Column(DateTime, nullable=False)
    old_precision = Column(String(30), nullable=True)
    new_precision = Column(String(30), nullable=True)
    old_status = Column(String(30), nullable=True)
    new_status = Column(String(30), nullable=True)
    slip_days = Column(Float, nullable=True)             # Set only for a certain slip of a day or more
    detected_at = Column(DateTime, default=utc_now, index=True)


class SourceCheckModel(Base):
    """Last fetch attempt and success per source and ticker, for sources whose newest item cannot show staleness
    (a company can go months without an SEC filing, so only the fetch itself proves the source is alive)."""
    __tablename__ = "source_checks"
    __table_args__ = (
        UniqueConstraint("source", "ticker", name="uq_source_checks_source_ticker"),
    )

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String(30), nullable=False)
    ticker = Column(String(10), nullable=False)
    status = Column(String(20), nullable=True)            # OK, NOT_APPLICABLE, DISABLED, ERROR
    last_attempt_at = Column(DateTime, nullable=True)
    last_success_at = Column(DateTime, nullable=True)
    detail = Column(Text, nullable=True)
    # Set while the source is failing: AUTH, INCOMPATIBLE, RATE_LIMITED, NETWORK or ERROR (source_health.py),
    # and when the current failure streak started. Both are cleared on the next success.
    error_kind = Column(String(20), nullable=True)
    error_since = Column(DateTime, nullable=True)


class SocialShadowDailyModel(Base):
    """Daily social sentiment from a third-party aggregate (Adanos X API), stored in shadow mode.

    Measured only: nothing in scoring, signals or the backtest reads this table. Each row is one UTC day as the
    provider reports it; the current day is partial and is overwritten on the next fetch. The shadow SSI columns
    are recomputed from the stored history on every fetch (app/scoring/social_shadow.py)."""
    __tablename__ = "social_shadow_daily"
    __table_args__ = (UniqueConstraint("provider", "ticker", "date", name="uq_social_shadow_provider_ticker_date"),)

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(20), nullable=False, default="ADANOS")
    ticker = Column(String(10), index=True, nullable=False)
    date = Column(String(10), index=True, nullable=False)  # UTC calendar day, YYYY-MM-DD
    mentions = Column(Integer, nullable=True)
    sentiment_score = Column(Float, nullable=True)  # Provider's own -1..+1 score
    bullish_pct = Column(Float, nullable=True)
    bearish_pct = Column(Float, nullable=True)
    buzz_score = Column(Float, nullable=True)
    raw_score = Column(Float, nullable=True)        # Opinion-only polarity 0..100 from the bullish/bearish shares
    baseline_score = Column(Float, nullable=True)   # Same scale, trailing SOCIAL_BASELINE_DAYS norm
    shadow_ssi = Column(Float, nullable=True)       # 50 + raw - baseline, clamped 0..100
    opinion_count = Column(Float, nullable=True)    # mentions x (bullish + bearish) share
    volume_ratio = Column(Float, nullable=True)     # mentions / trailing median mentions
    fetched_at = Column(DateTime, default=utc_now)
