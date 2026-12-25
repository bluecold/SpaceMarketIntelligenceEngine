import os
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class TickerConfig(BaseModel):
    symbol: str
    name: str
    narrative_entity: str
    aliases: List[str]
    sector: str = "Space Technology"
    is_private_or_test: bool = False
    is_tradable: bool = True
    market_symbol: Optional[str] = None
    exchange: str = "NASDAQ"
    validation_status: str = "VALIDATED"
    # X search terms when `$SYMBOL OR "name"` is too broad to page through (a bare "SpaceX" fills a page in ~1 minute)
    x_search_terms: Optional[str] = None
    # SEC registrant (10-digit CIK). None = resolved from the SEC ticker map on each run (cached 24h)
    sec_cik: Optional[str] = None
    # Launch calendar matching (app/collectors/launch_provider.py): launches of this provider, optionally only on
    # some vehicles, or launches whose name carries one of the payload terms
    launch_provider: Optional[str] = None
    launch_vehicles: List[str] = []
    launch_payload_terms: List[str] = []


# Core initial space stocks specified for SMIE v2.0
INITIAL_TICKERS = [
    TickerConfig(
        symbol="ASTS",
        launch_payload_terms=["BlueBird", "BlueWalker", "SpaceMobile"],
        name="AST SpaceMobile",
        narrative_entity="AST SpaceMobile",
        aliases=["$ASTS", "AST SpaceMobile", "ASTSpaceMobile", "ASTS_SpaceMobile", "BlueBird"],
        sector="Direct-to-Cell / Satellite Telecom",
        is_private_or_test=False,
        is_tradable=True,
        market_symbol="ASTS",
        exchange="NASDAQ",
        validation_status="VALIDATED"
    ),
    TickerConfig(
        symbol="RKLB",
        launch_provider="Rocket Lab",
        name="Rocket Lab",
        narrative_entity="Rocket Lab",
        aliases=["$RKLB", "Rocket Lab", "RocketLab", "Neutron rocket", "Electron rocket"],
        sector="Launch Vehicles & Space Systems",
        is_private_or_test=False,
        is_tradable=True,
        market_symbol="RKLB",
        exchange="NASDAQ",
        validation_status="VALIDATED"
    ),
    TickerConfig(
        symbol="SATL",
        launch_payload_terms=["Satellogic", "NewSat"],
        name="Satellogic",
        narrative_entity="Satellogic",
        aliases=["$SATL", "Satellogic", "Aleph-1"],
        sector="Geospatial & Earth Observation",
        is_private_or_test=False,
        is_tradable=True,
        market_symbol="SATL",
        exchange="NASDAQ",
        validation_status="VALIDATED"
    ),
    TickerConfig(
        symbol="SPCE",
        launch_provider="Virgin Galactic",
        name="Virgin Galactic",
        narrative_entity="Virgin Galactic",
        aliases=["$SPCE", "Virgin Galactic", "VirginGalactic", "VSS Unity", "Delta Class"],
        sector="Commercial Spaceflight & Tourism",
        is_private_or_test=False,
        is_tradable=True,
        market_symbol="SPCE",
        exchange="NYSE",
        validation_status="VALIDATED"
    ),
    TickerConfig(
        symbol="SPCX",
        launch_provider="SpaceX",
        launch_vehicles=["Starship"],  # Falcon flies several times a week: routine, not a calendar event
        name="SpaceX",
        narrative_entity="SpaceX",
        aliases=["$SPCX", "SpaceX", "Space X", "Starship", "Starlink"],
        sector="Launch Vehicles & Satellite Infrastructure",
        x_search_terms='$SPCX OR ("SpaceX" (stock OR shares OR IPO))',
        is_private_or_test=False,
        is_tradable=True,
        market_symbol="SPCX",
        exchange="NASDAQ",
        validation_status="VALIDATED"
    )
]

# Baseline Event Mapping: Global Space & Defense Events -> Company Impact Matrix
# Impact range: -1.0 (strongly negative) to +1.0 (strongly positive)
DEFAULT_EVENT_COMPANY_MAPPINGS: Dict[str, Dict[str, float]] = {
    "spacex_starship_orbital_success": {
        "SPCX": 0.50,
        "ASTS": 0.25,  # Benefits from Starship launch capacity for large BlueBird satellites
        "RKLB": 0.15,  # Validates commercial space economy, though competitive
        "SATL": 0.10,
        "SPCE": 0.05
    },
    "spacex_starlink_direct_to_cell_fcc_approval": {
        "SPCX": 0.40,
        "ASTS": -0.20, # Direct competitor to ASTS cellular broadband, but validates market
        "RKLB": 0.05
    },
    "nasa_artemis_moon_contract_expansion": {
        "RKLB": 0.35,  # Lunar CAPSTONE & exploration contracts
        "ASTS": 0.10,
        "SPCX": 0.30,
        "SATL": 0.15
    },
    "us_space_force_sda_defense_contracts": {
        "RKLB": 0.30,  # Space Systems spacecraft / buses
        "SATL": 0.30,  # Geospatial intelligence imaging contracts
        "ASTS": 0.15,  # Government secure cellular comms
        "SPCX": 0.25
    },
    "commercial_launch_cadence_record": {
        "RKLB": 0.30,
        "SPCX": 0.40,
        "ASTS": 0.10,
        "SATL": 0.10
    }
}


class Settings(BaseSettings):
    APP_NAME: str = "Space Market Intelligence Engine"
    APP_VERSION: str = "2.2.0"
    RULES_VERSION: str = "2.2.9"  # 2.2.9 = a latest candle without prices no longer drops the market data: the last priced candle is used. 2.2.8 = revenue growth and margins back in the fundamental score (Yahoo dropped the 'Total Revenue' row; snapshots from 9/12/2026 to 2.2.7 lack them). 2.2.7 = HIGH RISK modifier relative to the ticker's own volatility history (SMI and bands unchanged). 2.2.6 = news search bounded to NEWS_LOOKBACK_DAYS (was the first 20 results of any age), "crash" is a launch failure only with a vehicle in the headline, informational NO SENTIMENT modifier. 2.2.5 = SEC OFFERING gate (an EDGAR offering prospectus caps BUY at WATCH for SEC_FILING_ALERT_DAYS; the SMI is unchanged). 2.2.4 = REGULATORY_APPROVAL catalyst (FCC approvals/denials), price recaps without a percentage (session, pre-market, "what's going on"). Stored per snapshot: 2.2.0 = opinion-only SSI + baseline, FinTwitBERT, mirrored bands, v2.2 weights; 2.2.1 = opinion-only deduped news, PMS without sector-only proxies or range buckets; 2.2.2 = paginated X collection (SSI windows no longer ~20 tweets), price-recap headlines excluded from news polarity; 2.2.3 = more CAPITAL_RAISE wording (stock offering, debt-for-equity), informational EARNINGS modifier
    ENVIRONMENT: str = "development"  # "development", "testing", "production"
    DEBUG: bool = True
    DATABASE_URL: str = "sqlite:///./data/space_sentiment.db"
    TIMEZONE: str = "America/Argentina/Cordoba"
    
    # CORS Origins
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000"
    ]
    
    # Data Provenance and Mock Governance
    ALLOW_MOCK_FALLBACK: bool = False  # If False, unauthenticated/failing live collectors return empty datasets instead of generating fake mock data
    
    # X / Social Provider Settings
    # "twikit", "mock" or "off". "off" switches X collection off on purpose: no fetch, no SOURCE_ERROR alert,
    # and the social pillar is left out of the SMI (used since the 10/11/2026 X outage).
    X_PROVIDER: str = "twikit"
    X_AUTH_INFO_1: str = ""
    X_AUTH_INFO_2: str = ""
    X_PASSWORD: str = ""
    X_AUTH_TOKEN: str = ""
    X_CT0: str = ""
    X_COOKIES_FILE: str = "data/x_cookies.json"
    
    # Social Collector Params
    SOCIAL_LOOKBACK_HOURS: int = 24
    SOCIAL_MAX_POSTS_PER_TICKER: int = 100  # Legacy single-request size; twikit caps one page at 20 tweets
    # Until v2.2.2 one request per run stored the latest ~20 tweets (1-20 minutes of traffic for ASTS/RKLB/SPCX).
    # The collector now pages back to the last stored tweet or the lookback start, up to X_SEARCH_MAX_PAGES.
    X_SEARCH_MAX_PAGES: int = 10            # 20 tweets/page; X allows ~50 searches per 15 min per account
    X_SEARCH_PAGE_DELAY_SECONDS: float = 1.0
    SOCIAL_MIN_RELEVANCE: float = 0.40
    # Sentiment models are English-only; other languages are excluded from the SSI (~6.5% of relevant posts)
    SOCIAL_ALLOWED_LANGUAGES: List[str] = ["en"]
    SOCIAL_EXCLUDE_SPAM: bool = True  # Drop stock-promo bot posts (group invites, paid signals, hashtag campaigns)
    NEWS_MIN_RELEVANCE: float = 0.40
    # Google News orders results by relevance, not date: until 2.2.6 the first 20 of an unbounded search mixed in
    # months-old articles for SATL/SPCE and dropped most of the last 3 days for ASTS/SPCX
    NEWS_LOOKBACK_DAYS: int = 3    # Search window, scoring window and catalyst alert window
    NEWS_MAX_RESULTS: int = 100    # Google News RSS returns at most 100 items per search
    NEWS_RETRY_DELAYS_SECONDS: List[float] = [5.0, 20.0]  # Waits before each retry after HTTP 429/503 (about 3% of fetches)
    NEWS_HALF_LIFE_HOURS: float = 12.0  # News recency decay; 24h kept a rally's headlines dominant for 2-3 sessions after it ended
    NEWS_EXCLUDE_PRICE_RECAPS: bool = True  # "Stock Falls 6%"-style headlines without a catalyst carry no direction (18% of Oct-2026 headlines)
    NEWS_MIN_OPINION_EVIDENCE: float = 2.0  # Recency x importance weight (~2 fresh opinionated headlines) for a full-strength news score
    # SSI baseline: X polarity is measured against the ticker's own trailing norm (excluding the lookback window)
    EARNINGS_WARNING_DAYS: int = 7  # Calendar days ahead that add the informational EARNINGS modifier (never moves the signal)
    SOCIAL_BASELINE_DAYS: int = 14
    SOCIAL_BASELINE_PRIOR_WEIGHT: float = 10.0  # Pseudo-weight (~10-15 posts) shrinking thin baselines towards neutral
    SOCIAL_BASELINE_MIN_DAYS: float = 3.0       # History needed before mention_volume_ratio is reported
    SOCIAL_ATTENTION_SPIKE_RATIO: float = 2.0   # Mentions >= 2x the ticker's normal daily rate -> ATTENTION_SPIKE alert
    # Posts collected before this date came from single-page searches, so their daily counts reflect how many
    # runs happened, not how many mentions there were. They still feed the polarity baseline, not the mention rate.
    SOCIAL_VOLUME_SINCE: str = "2026-10-23T19:15:00"  # UTC, v2.2.2 deployment
    ENGAGEMENT_SCALE_DIVISOR: float = 10.0  # Scales log1p engagement: ln(1 + ~22,000) ≈ 10.0 maps high engagement to ~2.0x weight
    
    # Prediction Market (Polymarket) Settings
    POLYMARKET_ENABLED: bool = True
    POLYMARKET_PROVIDER: str = "polymarket"  # "polymarket" or "mock"
    POLYMARKET_API_URL: str = "https://gamma-api.polymarket.com"
    POLYMARKET_MIN_QUALITY: float = 30.0  # Quality threshold below which weight becomes 0
    POLYMARKET_LOOKBACK_HOURS: int = 24
    # LIVE markets still ACTIVE in the DB but missing from the open-markets sweep get looked up by id
    # (at most this many per run) so a contract that closed or resolved stops showing as active
    POLYMARKET_RECONCILE_MAX: int = 25

    # News Provider
    NEWS_PROVIDER: str = "rss"  # "rss" or "mock"

    # SEC EDGAR dilution monitor (app/collectors/sec_edgar_provider.py): alerts plus the SEC OFFERING modifier,
    # never the SMI. Since 2.2.5 an OFFERING filing also caps BUY at WATCH (SEC_OFFERING_GATE_ENABLED). The SEC requires a User-Agent naming the requester and a
    # contact ("SMIE research name@example.com"); while it is empty the collector stays disabled.
    SEC_EDGAR_ENABLED: bool = True
    SEC_PROVIDER: str = "edgar"          # "edgar" or "mock"
    SEC_USER_AGENT: str = ""
    SEC_HISTORY_DAYS: int = 400          # Filings kept per fetch (the submissions index covers ~1 year or 1,000 filings)
    SEC_FILING_ALERT_DAYS: float = 5.0   # A filing raises alerts / the modifier for this many days after acceptance (same as the CATALYST grace)
    # Phase 2 (2.2.5): an OFFERING filing (424B prospectus) inside SEC_FILING_ALERT_DAYS caps BUY / STRONG BUY at WATCH,
    # in the live engine and in both backtest models. Event study: -7.3% abnormal return over 3 sessions (33 deals).
    SEC_OFFERING_GATE_ENABLED: bool = True

    # Launch calendar (Launch Library 2, app/collectors/launch_provider.py): free, no key, 15 requests/hour per IP,
    # one request per fetch. Adds the informational LAUNCH IN nD modifier and records date changes in
    # launch_changes; it never changes the SMI or the band.
    LAUNCH_CALENDAR_ENABLED: bool = True
    LAUNCH_API_URL: str = "https://ll.thespacedevs.com/2.3.0"
    LAUNCH_FETCH_INTERVAL_MINUTES: int = 30  # Runs closer together reuse the stored calendar
    LAUNCH_LOOKBACK_DAYS: int = 7            # Past days included in the request, to record results
    LAUNCH_WARNING_DAYS: int = 3             # Calendar days ahead that add the modifier (dated Go/TBC launches only)
    LAUNCH_SLIP_NOTICE_DAYS: int = 5         # A detected slip is mentioned in the explanation for this many days
    LAUNCH_STALE_HOURS: float = 24.0         # Rows not confirmed by a fetch within this time are not shown

    # Shadow social source (app/collectors/adanos_provider.py, app/scoring/social_shadow.py): daily X sentiment
    # aggregates from the Adanos free plan, stored in social_shadow_daily and measured only. Nothing in the SMI,
    # the signal or the backtest reads it. Free plan: 250 requests/month and 30 days of history, so the pipeline
    # fetches at most once per ADANOS_FETCH_INTERVAL_HOURS (5 requests per fetch, ~150/month at one per day).
    ADANOS_SHADOW_ENABLED: bool = False
    ADANOS_API_KEY: str = ""
    ADANOS_BASE_URL: str = "https://api.adanos.com"
    ADANOS_FETCH_INTERVAL_HOURS: float = 20.0
    ADANOS_HISTORY_DAYS: int = 30        # First fetch per ticker (the free plan's history limit)
    ADANOS_REFETCH_DAYS: int = 3         # Later fetches re-read the last days, since the current day is partial
    
    # Sentiment Model
    SENTIMENT_MODEL: str = "heuristic"  # News model: "heuristic" or "ProsusAI/finbert"
    USE_FINBERT: bool = False           # Enables local transformer models (news and X posts)
    # X/Twitter model. FinTwitBERT understands trading slang but is overconfident and bullish-biased, so only
    # |P(bull) - P(bear)| >= 0.90 counts as an opinion (blind review of 137 tweets: opinion precision 64% vs 17%
    # for FinBERT, polarity flips 0.5% vs 2.8%). Revert with "ProsusAI/finbert" and 0.20.
    SOCIAL_SENTIMENT_MODEL: str = "StephanAkkerman/FinTwitBERT-sentiment"
    SOCIAL_SENTIMENT_THRESHOLD: float = 0.90
    
    # SMIE v2.2 Scoring Weights (Total 100%): sentiment pillars drive the index (80%), technicals frame it.
    # Before v2.2 momentum weighed 0.25 and explained ~58% of SMI movement while social explained ~4%.
    WEIGHT_SOCIAL: float = 0.35        # SSI (Social Sentiment)
    WEIGHT_PREDICTION: float = 0.15    # PMS (Prediction Market Score)
    WEIGHT_NEWS: float = 0.30          # News & Catalysts
    WEIGHT_MOMENTUM: float = 0.10      # Technical context: no momentum variant predicted forward returns on 2y of prices
    WEIGHT_FUNDAMENTALS: float = 0.10  # Fundamentals
    WEIGHT_RISK: float = 0.0           # Decoupled from directional SMI (used as Capital Preservation Gate)
    
    # Dynamic Backtesting Weight Feedback (Closed-Loop Optimization)
    ENABLE_DYNAMIC_WEIGHT_FEEDBACK: bool = False
    DYNAMIC_WEIGHT_MIN_TRADES: int = 30
    DYNAMIC_WEIGHT_PRED_MIN: float = 0.05
    DYNAMIC_WEIGHT_PRED_MAX: float = 0.25
    
    # Signal thresholds: bands mirrored around 50.0. Bullish bands use >=, bearish bands use <=.
    #   STRONG BUY >= 85 | BUY [70, 85) | WATCH [55, 70) | HOLD (45, 55) | CAUTION (30, 45] | AVOID (15, 30] | STRONG AVOID <= 15
    THRESHOLD_STRONG_BUY: float = 85.0    # SMI >= 85.0 (+35 over 50.0)
    THRESHOLD_BUY: float = 70.0           # SMI >= 70.0 (+20 over 50.0)
    THRESHOLD_WATCH: float = 55.0         # SMI >= 55.0 (+5 over 50.0)
    THRESHOLD_HOLD: float = 45.0          # SMI <= 45.0 leaves HOLD for CAUTION (-5 under 50.0)
    THRESHOLD_AVOID: float = 30.0         # SMI <= 30.0 (-20 under 50.0, mirror of BUY)
    THRESHOLD_STRONG_AVOID: float = 15.0  # SMI <= 15.0 (-35 under 50.0, mirror of STRONG BUY)
    # Capital-preservation gate: risk_score below this caps STRONG BUY to BUY (absolute risk)
    RISK_GATE_THRESHOLD: float = 35.0
    # HIGH RISK modifier (2.2.7): 30-day volatility at or above this percentile of the ticker's own past year. The
    # absolute risk_score flagged ASTS, RKLB, SATL and SPCE in ~97% of snapshots, so the label carried no information.
    HIGH_RISK_VOL_PERCENTILE: float = 80.0
    HIGH_RISK_MIN_HISTORY: int = 60  # 30-day volatility readings needed before the percentile is reported
    
    # Divergence Engine thresholds
    DIVERGENCE_EARLY_REVERSAL_DELTA: float = 15.0  # 24h probability change threshold (+/- 15 pp)
    
    # Prediction Market Score (PMS) Calibration
    PMS_WEIGHT_MOMENTUM: float = 0.60       # Probability Momentum (24h) weight (real-time smart money alpha)
    PMS_WEIGHT_LEVEL: float = 0.40          # Calibrated probability level weight
    PMS_DEFAULT_BASE_RATE: float = 0.20     # Calibrated base-rate anchor for aerospace innovation milestones
    PMS_MIN_BASE_RATE: float = 0.005        # Floor for the base-rate anchor (a 0.05 floor read every long-shot market as bearish)
    # Sector events only proxy for a ticker without markets of its own: for ASTS/RKLB/SATL/SPCE they reduced to
    # Starship markets that sat at 47-49 every day (Oct 2026 review). Off = such tickers get no PMS (pillar excluded).
    PMS_ALLOW_SECTOR_ONLY: bool = False
    
    # Strategy & Volume Thresholds (Option A - Institutional Quality)
    VOLUME_RATIO_INSTITUTIONAL_BUY: float = 1.2  # +20% volume threshold for institutional confirmation
    VOLUME_RATIO_MIN_CONFIRMATION: float = 1.0   # Baseline 20-period average volume
    VOLUME_RATIO_WEAKNESS: float = 0.8           # -20% volume threshold indicating lack of conviction
    CLOSE_POSITION_MIN_BULLISH: float = 0.60     # Top third close for bullish candle control
    ATR_NORMALIZED_K: float = 0.08               # Scale-invariant volatility multiplier (8% of ATR)
    
    # Scheduler
    ENABLE_SCHEDULER: bool = False
    JOB_INTERVAL_MINUTES: int = 60

    # Source freshness (app/monitoring/freshness.py): age of the newest item of each source at the time of a
    # successful run. A provider can answer without error and still return nothing new (twikit with an expired
    # session, a news feed repeating old items, a lagging price feed). Calibrated on 55 runs, 8/10-2/11/2026:
    # newest X post was at most 2.7h old (SATL), newest news item across tickers 4.9h, newest Polymarket
    # snapshot 0.2h. Per-ticker news is not checked: SATL legitimately goes 4-5 days without an article.
    SOCIAL_STALE_HOURS: float = 12.0
    NEWS_STALE_HOURS: float = 24.0
    POLYMARKET_STALE_HOURS: float = 6.0
    # EDGAR is checked on the last successful fetch, not on the newest filing: companies go months without one
    SEC_STALE_HOURS: float = 48.0
    # Fetch errors (app/monitoring/source_health.py). AUTH (credentials rejected) and INCOMPATIBLE (the source
    # changed its protocol) never heal by themselves and raise a CRITICAL SOURCE_ERROR alert on the first failed
    # fetch. Transient kinds (NETWORK, RATE_LIMITED, ERROR) alert as WARNING once the failure streak spans this
    # many hours of attempts, and as CRITICAL after the second threshold. Freshness above stays the backstop for
    # sources that answer without error but bring nothing new.
    SOURCE_ERROR_WARNING_HOURS: float = 1.0
    SOURCE_ERROR_CRITICAL_HOURS: float = 6.0
    # The price feed must carry the latest session that opened at least this long ago (US holiday calendar)
    MARKET_CANDLE_GRACE_MINUTES: int = 60
    # With the scheduler on, no successful run for this many intervals marks the pipeline itself as stale
    PIPELINE_STALE_INTERVALS: float = 3.0

    # API Security
    API_SECRET_KEY: Optional[str] = None  # Optional API Key for protected endpoints (POST /api/jobs/run)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()


def x_collection_off() -> bool:
    """True when X collection is switched off on purpose (X_PROVIDER="off")."""
    return (settings.X_PROVIDER or "").strip().lower() in ("off", "disabled", "none")
