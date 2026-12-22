import math
import re
from datetime import datetime, timezone
from typing import List, Tuple, Optional, Dict, Any
from app.config import settings

CATALYST_CONFIG = {
    "SATELLITE_DEPLOYMENT": {
        "keywords": [
            "satellite deployment", "satellites deployed", "satellite deployed",
            "deployed satellites", "reaches orbit", "reached orbit", "placed in orbit",
            "inserted into orbit", "constellation deployment",
            "direct to cell", "direct-to-cell", "into orbit", "launches satellites",
            "launched satellites", "deploys satellites"
        ],
        "direction": "BULLISH",
        "importance": "HIGH"
    },
    "LAUNCH": {
        "keywords": [
            "launch", "launches", "launching", "test launch", "orbital launch",
            "rocket launch", "satellite launch", "space launch", "boca chica",
            "electron rocket", "neutron rocket", "starship", "lift off", "liftoff"
        ],
        "direction": "BULLISH",
        "importance": "HIGH"
    },
    "FAA_APPROVAL": {
        "keywords": ["faa license", "faa approval", "environmental review", "launch license", "cleared for launch"],
        "direction": "BULLISH",
        "importance": "HIGH"
    },
    "REGULATORY_APPROVAL": {
        # Matched by detect_regulatory_approval() (regulator + approval verb, either order), not by this list;
        # kept here so the category, direction and importance live next to the others.
        "keywords": ["fcc approval", "fcc approves", "fcc grants", "fcc authorization", "fcc license"],
        "direction": "BULLISH",
        "importance": "HIGH"
    },
    "GOVERNMENT_CONTRACT": {
        "keywords": ["government contract", "defense contract", "sda contract", "military contract", "federal contract"],
        "direction": "BULLISH",
        "importance": "CRITICAL"
    },
    "PARTNERSHIP": {
        "keywords": ["partnership", "mno", "partner", "agreement", "collaboration", "verizon", "at&t"],
        "direction": "BULLISH",
        "importance": "HIGH"
    },
    "REVENUE": {
        "keywords": [
            "revenue beat", "revenue beats", "earnings beat", "earnings beats",
            "guidance beat", "record revenue", "record sales", "revenue surge",
            "revenue surges", "profitable quarter", "profit beats", "revenue growth",
            "revenue grows", "arr growth"
        ],
        "direction": "BULLISH",
        "importance": "MEDIUM"
    },
    "TECHNICAL_MILESTONE": {
        "keywords": ["hot fire", "engine test", "fairing", "stage 1", "milestone", "payload", "qualification"],
        "direction": "BULLISH",
        "importance": "MEDIUM"
    },
    "CAPITAL_RAISE": {
        "keywords": [
            "dilution", "share offering", "shares offering", "public offering",
            "common stock offering", "direct offering", "secondary offering",
            "registered direct", "registered direct offering", "equity offering",
            "convertible notes", "convertible senior notes", "convertible debt",
            "convertible debentures", "notes offering", "prices convertible notes",
            "prices offering", "prices public offering", "at-the-market",
            "at the market", "atm offering", "atm facility", "atm program",
            "atm sales", "atm agreement", "capital raise",
            "debt offering", "private placement", "pipe financing", "pipe offering",
            "stock offering", "debt-for-equity", "debt for equity"
            # 'cash burn' is deliberately absent: it is an ongoing risk (covered by fundamentals runway), not a raise event
        ],
        "direction": "BEARISH",
        "importance": "HIGH"
    },
    "LAUNCH_FAILURE": {
        "keywords": [
            "launch failure", "failed launch", "explosion", "explodes", "exploded", "exploding",
            "blew up", "blows up", "blown up", "broke apart", "breaks apart", "disintegrated",
            "rud", "rapid unscheduled disassembly", "lost vehicle", "mission failure",
            "payload lost", "booster lost", "lost contact", "failed to reach orbit",
            "crash", "crashed", "engine failure"
        ],
        "direction": "BEARISH",
        "importance": "CRITICAL"
    },
    "LAUNCH_DELAY": {
        "keywords": [
            "launch delay", "launch delays", "delay", "delayed", "delays",
            "rescheduled", "postponed", "launch abort", "anomaly", "scrubbed",
            "scrub", "grounded", "launch hold", "countdown hold",
            "countdown on hold", "pad hold"
        ],
        "direction": "BEARISH",
        "importance": "HIGH"
    },
    "ANALYST_DOWNGRADE": {
        "keywords": ["downgrade", "underweight", "sell rating", "price target cut"],
        "direction": "BEARISH",
        "importance": "MEDIUM"
    }
}


def calculate_engagement_score(likes: int, reposts: int, replies: int, views: int) -> float:
    """
    Calculate log-scaled engagement score:
    engagement = log1p(likes + 2*reposts + 1.5*replies + views/1000)
    """
    normalized_views = float(views) / 1000.0 if views else 0.0
    weighted_sum = float(likes) + 2.0 * float(reposts) + 1.5 * float(replies) + normalized_views
    return math.log1p(weighted_sum)


def calculate_recency_weight(created_at: datetime, reference_now: Optional[datetime] = None, half_life_hours: float = 12.0) -> float:
    """
    Exponential decay weight based on age in hours.
    weight = exp(-lambda * age_hours)
    """
    created_at_utc = created_at.replace(tzinfo=timezone.utc) if created_at.tzinfo is None else created_at.astimezone(timezone.utc)
    
    if reference_now is not None:
        now_utc = reference_now.replace(tzinfo=timezone.utc) if reference_now.tzinfo is None else reference_now.astimezone(timezone.utc)
    else:
        now_utc = datetime.now(timezone.utc)

    age_seconds = max(0.0, (now_utc - created_at_utc).total_seconds())
    age_hours = age_seconds / 3600.0
    
    decay_lambda = math.log(2.0) / half_life_hours
    weight = math.exp(-decay_lambda * age_hours)
    return round(weight, 4)


def calculate_relevance_score(text: str, symbol: str, aliases: List[str]) -> float:
    """
    Calculates relevance score from 0.0 to 1.0 based on keyword match.
    """
    clean_text = text.lower()
    
    # Exact ticker match with $ prefix
    if f"${symbol.lower()}" in clean_text:
        return 1.0
        
    # Check aliases
    for alias in aliases:
        if alias.lower() in clean_text:
            return 0.85
            
    # Standalone symbol match
    if re.search(r'\b' + re.escape(symbol.lower()) + r'\b', clean_text):
        return 0.75

    # Secondary space terms alone without ticker/alias do not meet min relevance threshold (P1.4 audit fix)
    space_generic = ["satellite", "orbit", "space", "launch", "rocket"]
    if any(g in clean_text for g in space_generic):
        return 0.25

    return 0.10


IMPORTANCE_RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}

# Semantic entity and action lexicons for contextual catalyst resolution
# Semantic entity and action lexicons for contextual catalyst resolution
GOV_AGENCIES = [
    "nasa", "space force", "dod", "pentagon", "sda", "usaf", "darpa", "nro",
    "department of defense", "defense department", "space development agency"
]
CONTRACT_TERMS = ["contract", "contracts", "agreement", "agreements", "task order", "award", "awards", "awarded", "procurement", "grant", "deal"]

CONTRACT_CANCELLATION_PATTERNS = [
    # cancel/cancelled/cancelling contract/award/deal
    r"\b(?:cancels?|cancelled|canceled|canceling|cancelling|cancellation)\b(?:\s+\w+){0,4}\s+\b(?:contract|award|task\s+order|agreement|deal|grant)\b",
    r"\b(?:contract|award|task\s+order|agreement|deal|grant)\b(?:\s+\w+){0,4}\s+\b(?:cancelled|canceled|canceling|cancelling|cancellation)\b",
    # terminate/terminated contract/award/deal
    r"\b(?:terminates?|terminated|terminating|termination)\b(?:\s+\w+){0,4}\s+\b(?:contract|award|task\s+order|agreement|deal)\b",
    r"\b(?:contract|award|task\s+order|agreement|deal)\b(?:\s+\w+){0,4}\s+\b(?:terminated|termination)\b",
    # revoke/rescind/scrap contract
    r"\b(?:revokes?|revoked|revoking|rescinds?|rescinded|rescinding|scraps?|scrapped|scrapping)\b(?:\s+\w+){0,4}\s+\b(?:contract|award|task\s+order|deal)\b",
    r"\b(?:contract|award|task\s+order|deal)\b(?:\s+\w+){0,4}\s+\b(?:revoked|rescinded|scrapped)\b",
    # loses/lost contract/award/deal
    r"\b(?:lost|loses|losing)\b(?:\s+\w+){0,3}\s+\b(?:contract|award|deal)\b",
    # loss of contract/award, contract loss
    r"\b(?:loss\s+of)\s+(?:the\s+|a\s+|its\s+)?(?:contract|award|deal)\b",
    r"\b(?:contract|award|deal)\s+loss(?:es)?\b",
    # dropped/cut from contract/program
    r"\b(?:dropped\s+from|cut\s+from)\s+(?:the\s+|a\s+)?(?:contract|program|award)\b"
]

PARTNERSHIP_CANCELLATION_PATTERNS = [
    r"\b(?:cancels?|cancelled|canceled|canceling|cancelling|cancellation)\b(?:\s+\w+){0,4}\s+\b(?:partnership|collaboration|agreement|mou|mno\s+deal)\b",
    r"\b(?:partnership|collaboration|agreement|mou|mno\s+deal)\b(?:\s+\w+){0,4}\s+\b(?:cancelled|canceled|canceling|cancelling|cancellation)\b",
    r"\b(?:terminates?|terminated|terminating|termination)\b(?:\s+\w+){0,4}\s+\b(?:partnership|collaboration|agreement|mou)\b",
    r"\b(?:partnership|collaboration|agreement|mou)\b(?:\s+\w+){0,4}\s+\b(?:terminated|termination)\b",
    r"\b(?:dissolves?|dissolved|dissolving|ends?|ended|ending)\b(?:\s+\w+){0,3}\s+\b(?:partnership|collaboration|agreement)\b",
    r"\b(?:drops?|dropped|dropping)\b(?:\s+\w+){0,3}\s+\b(?:partner|partnership)\b"
]

FAA_DENIAL_PATTERNS = [
    r"\bdeni(es|ed)\b",
    r"\breject(s|ed|ing)?\b",
    r"\bgrounds?\b",
    r"\brevok(es|ed|ing)\b",
    r"\bsuspend(s|ed|ing)?\b"
]

# FCC / spectrum regulators: licences and authorizations are the gating events for ASTS, SATL and Starlink
# ("FCC approves Starmind data center satellites", "AST SpaceMobile wins FCC nod for commercial service").
# Before v2.2.4 only "fcc license" matched, so FinBERT read "pares losses following FCC approval" as bearish.
_REGULATOR = r"(?:fcc|federal communications commission|ofcom|itu|ised|ntia)"
_APPROVAL_TERM = (r"(?:approv(?:e|es|ed|al|als|ing)|grant(?:s|ed|ing)?|authori[sz](?:e|es|ed|ation|ations|ing)|"
                  r"clear(?:s|ed|ance)?|green[- ]?light(?:s|ed)?|licen[cs](?:e|es|ed|ing)|nod|okays?|okayed|"
                  r"sign(?:s|ed)? off|waiver)")
_REJECTION_TERM = (r"(?:den(?:y|ies|ied|ial)|reject(?:s|ed|ion|ing)?|revok(?:e|es|ed|ing)|revocation|dismiss(?:es|ed)?|"
                   r"block(?:s|ed|ing)?|halt(?:s|ed)?|suspend(?:s|ed)?|pauses?|paused)")
REGULATORY_APPROVAL_PATTERNS = [
    re.compile(rf"\b{_REGULATOR}\b(?:\W+\w+){{0,6}}?\W+{_APPROVAL_TERM}\b", re.I),
    re.compile(rf"\b{_APPROVAL_TERM}\b(?:\W+\w+){{0,4}}?\W+(?:from|by)\W+(?:the\W+)?{_REGULATOR}\b", re.I),
    re.compile(rf"\b{_REGULATOR}\W+{_APPROVAL_TERM}\b", re.I),
]
REGULATORY_REJECTION_PATTERNS = [
    re.compile(rf"\b{_REGULATOR}\b(?:\W+\w+){{0,6}}?\W+{_REJECTION_TERM}\b", re.I),
    re.compile(rf"\b{_REJECTION_TERM}\b(?:\W+\w+){{0,4}}?\W+(?:from|by)\W+(?:the\W+)?{_REGULATOR}\b", re.I),
]
# Not an event yet: the approval is being sought or awaited
REGULATORY_PENDING_PATTERNS = [
    re.compile(rf"\b(?:seek(?:s|ing)?|sought|await(?:s|ing|ed)?|wait(?:s|ing)? for|pending|request(?:s|ed|ing)?|"
               rf"appl(?:y|ies|ied|ying) for|files? for|filed for|hopes? for|needs?|without|ahead of)\b"
               rf"(?:\W+\w+){{0,3}}?\W+{_REGULATOR}\b", re.I),
    re.compile(rf"\b{_REGULATOR}\b(?:\W+\w+){{0,3}}?\W+(?:filing|application|request|decision)\b", re.I),
]
# A third party lobbying the regulator ("Viasat Urges FCC To Reject AST", "Claims Rival Uses FCC To Block
# Competitors") is not a decision in either direction
REGULATORY_THIRD_PARTY_PATTERN = re.compile(
    rf"\b(?:urg(?:e|es|ed|ing)|ask(?:s|ed|ing)?|petition(?:s|ed|ing)?|call(?:s|ed)? on|lobb(?:y|ies|ied|ying)|"
    rf"press(?:es|ed|ing)?|push(?:es|ed|ing)?|us(?:e|es|ed|ing))\b(?:\W+\w+){{0,2}}?\W+(?:the\W+)?{_REGULATOR}\W+to\b", re.I)
# Approval of the named company's own business; "starmind" is SpaceX's orbital data-center constellation
_OWN_EXTRA_ALIASES = {"spcx": ["starlink", "starmind", "space x"]}


def _approval_is_for_other_company(clean_text: str, ticker: Optional[str]) -> bool:
    """True when every regulator-first approval names another company right after the verb
    ("FCC Clears Amazon's $11.5B Globalstar Deal" is not news about ASTS)."""
    if not ticker:
        return False
    own = COMPETITOR_ALIASES.get(ticker.lower(), [ticker.lower()]) + _OWN_EXTRA_ALIASES.get(ticker.lower(), [])
    spans = [m for p in (REGULATORY_APPROVAL_PATTERNS[0], REGULATORY_APPROVAL_PATTERNS[2]) for m in p.finditer(clean_text)]
    if not spans:
        return False
    for m in spans:
        obj = clean_text[m.end():m.end() + 40]
        names_other = _mentions_known_company(obj)
        names_own = any(re.search(rf"\b{re.escape(a.lower())}\b", obj) for a in own)
        if names_own or not names_other:
            return False
    return True


def detect_regulatory_approval(clean_text: str, ticker: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """BULLISH for a granted licence/authorization, BEARISH for a denial or revocation, None when pending,
    requested by a third party, or granted to another named company."""
    if not re.search(rf"\b{_REGULATOR}\b", clean_text, re.I):
        return None
    if REGULATORY_THIRD_PARTY_PATTERN.search(clean_text):
        return None
    if any(p.search(clean_text) for p in REGULATORY_REJECTION_PATTERNS):
        return {"category": "REGULATORY_APPROVAL", "direction": "BEARISH", "importance": "HIGH",
                "keyword": "regulatory denial/revocation"}
    approved = any(p.search(clean_text) for p in REGULATORY_APPROVAL_PATTERNS)
    if not approved or _approval_is_for_other_company(clean_text, ticker):
        return None
    if any(p.search(clean_text) for p in REGULATORY_PENDING_PATTERNS):
        # "Receives FCC approval after its 2024 application" is still an approval; only a sought/awaited one is not
        if not re.search(r"\b(?:receiv(?:es|ed|ing)|wins?|won|gets?|got|secur(?:es|ed)|grant(?:s|ed)|approv(?:es|ed)|"
                         r"authori[sz](?:es|ed)|clear(?:s|ed)|green[- ]?lit|green[- ]?lights?)\b", clean_text, re.I):
            return None
    return {"category": "REGULATORY_APPROVAL", "direction": "BULLISH", "importance": "HIGH",
            "keyword": "regulatory approval"}


FIGURATIVE_EXPLOSION_PATTERNS = [
    r"\bexplosions?\s+(?:of|in)\s+(?:demand|growth|interest|sales|activity|volume|revenue|users|orders|popularity|traffic|capacity)\b",
    r"\b(?:demand|growth|interest|sales|popularity|revenue|activity|volume)\s+(?:explodes|exploded|exploding)\b",
    r"\b(?:explodes|exploded|exploding)\s+(?:in\s+popularity|higher|upward|up|onto\s+the\s+scene)\b",
    r"\b(?:stock|stocks|shares?|price|calls?|options?)\s+(?:explodes|exploded|exploding|blew\s+up|blows\s+up)\b"
]

EXPLOSION_KEYWORDS = ("explosion", "explodes", "exploded", "exploding", "blew up", "blows up", "blown up")

# Bare delay/anomaly words also describe corporate events ('delays earnings report'); they need launch context
GENERIC_DELAY_KEYWORDS = ("delay", "delayed", "delays", "rescheduled", "postponed", "anomaly", "scrubbed", "scrub", "grounded")

FINANCIAL_DELAY_PATTERNS = [
    r"\b(?:delay(?:s|ed|ing)?|postpone(?:s|d)?|reschedule(?:s|d)?)\s+(?:(?:its|the|their|a|an)\s+)?(?:[a-z0-9'-]+\s+){0,2}"
    r"(?:earnings|results|report|filing|10-k|10-q|annual\s+meeting|shareholder\s+meeting|vote|merger|acquisition|closing|"
    r"conference\s+call|investor\s+day|offering|ipo|listing|payment|dividend)\b",
    r"\b(?:earnings|results|report|filing|10-k|10-q|meeting|vote|merger|acquisition|closing|ipo|listing|payment|dividend)\s+"
    r"(?:[a-z0-9'-]+\s+){0,2}(?:delayed|postponed|rescheduled)\b"
]

# Context for generic delay words: aerospace terms plus launch/flight vocabulary.
# Company names containing 'rocket' are stripped first so 'Rocket Lab' alone does not count as context.
DELAY_CONTEXT_EXTRA_TERMS = {"launch", "launches", "launching", "flight", "test flight", "maiden", "debut", "deployment"}
COMPANY_NAME_CONTEXT_NOISE = [r"\brocket\s*lab\b"]

# Partnership words that are too generic on their own; they need a non-excluded context
WEAK_PARTNERSHIP_KEYWORDS = ("agreement", "partner")

PARTNERSHIP_EXCLUSION_PATTERNS = [
    r"\bsettle(?:s|d|ment)?\b",
    r"\b(?:merger|credit|loan|underwriting|sales|(?:securities|stock|share)\s+purchase|equity\s+distribution|"
    r"lease|employment|separation|non-disclosure|plea|forbearance|indenture|license\s+termination)\s+agreements?\b",
    r"\b(?:managing|general|senior|limited|founding)\s+partners?\b",
    r"\bpartner\s+at\b"
]

# Known space-sector companies used to validate competitor rivalry phrases ('X beats Y')
COMPETITOR_ALIASES: Dict[str, List[str]] = {
    "rklb": ["rocket lab", "rklb", "electron", "neutron"],
    "asts": ["ast spacemobile", "ast spacemobile inc", "spacemobile", "asts", "bluebird", "ast"],
    "lunr": ["intuitive machines", "lunr", "nova-c"],
    "spcx": ["spacex", "spcx", "starship", "falcon"],
    "spce": ["virgin galactic", "spce"],
    "satl": ["satellogic", "satl"],
    "bksy": ["blacksky", "bksy"],
    "pl": ["planet labs", "planet labs pbc", "planet labs inc", "planet", "pl"],
    "rdw": ["redwire", "redwire space", "rdw"],
    "mnts": ["momentus", "mnts"],
    "llap": ["terran orbital", "llap"]
}
OTHER_SPACE_COMPANIES = [
    "blue origin", "ula", "united launch alliance", "firefly", "relativity", "relativity space",
    "boeing", "lockheed", "lockheed martin", "northrop", "northrop grumman", "kuiper", "amazon",
    "oneweb", "eutelsat", "starlink", "viasat", "iridium", "globalstar", "maxar", "astra"
]


def _mentions_known_company(phrase: str) -> bool:
    p = phrase.lower()
    names = [a for aliases in COMPETITOR_ALIASES.values() for a in aliases] + OTHER_SPACE_COMPANIES
    return any(re.search(r'\b' + re.escape(n) + r'\b', p) for n in names)

FINANCIAL_CRASH_PATTERNS = [
    r"\b(?:stock|shares?|market|price|valuation|equity)\s+(?:[a-z0-9'-]+\s+){0,2}crash(?:es|ed|ing)?\b",
    r"\bcrash(?:es|ed)?\s+(?:after\s+earnings|post-earnings|following\s+earnings|in\s+trading|on\s+results|on\s+guidance)\b",
    r"\b(?:crashed|crashing)\s+(?:\d+%\s+|over\s+\d+%\s+|more\s+than\s+\d+%\s+)?(?:after|following|on|today|yesterday|this\s+week)\b",
    r"\bcrash(?:es|ed)?\s+\d+%\b",
    # Investor stance about "the crash": "Why I Remain Bullish Despite The Crash" (v2.2.6)
    r"\b(?:bullish|bearish|buy|buying|upgrad(?:e|ed|ing)|downgrad(?:e|ed|ing))\b.{0,60}\b(?:after|despite|following|since|on)\s+(?:the|this|its)\s+crash\b"
]

# A bare "crash" is a launch failure only when the text names a vehicle or a flight; otherwise it is the share price
CRASH_CONTEXT_EXTRA_TERMS = {
    "spaceship", "spaceshiptwo", "spaceplane", "aircraft", "plane", "jet", "helicopter", "drone", "lander",
    "test flight", "flight", "pilot", "pilots", "crew", "launch", "landing", "engine", "prototype",
    "ocean", "debris", "crash site", "faa", "ntsb"
}

ANALYST_HOLD_PATTERNS = [
    r"\b(?:analysts?|firm|wall\s+street|brokerage)\s+(?:keeps?|maintains?|reiterates?|initiates?|has)\s+(?:a\s+)?hold\b",
    r"\bhold\s+rating\b",
    r"\brated\s+hold\b",
    r"\bhold\s+recommendation\b",
    r"\bkeep\s+hold\b"
]

EARNINGS_NEGATIVE_PATTERNS = [
    r"\b(?:net\s+loss|loss\s+widens?|miss(?:es|ed)?\s+(?:earnings|revenue|estimates|expectations)|quarterly\s+loss)\b"
]

HYPOTHETICAL_PATTERNS = [
    r"^\s*(?:what\s+if|could|would|might|hypothetically)\b",
    r"\b(?:what\s+if|speculation:|rumor:|unconfirmed:|hypothetical)\b"
]

HISTORICAL_PATTERNS = [
    r"\b(?:in\s+(?:19\d\d|20[01]\d|202[0-3])|years\s+ago|historically|in\s+the\s+past|back\s+in\s+(?:19\d\d|20\d\d)|anniversary\s+of)\b"
]

NON_AEROSPACE_LAUNCH_PATTERNS = [
    # Offerings & Capital raises: "launches $500M share offering", "launches notes offering"
    r"\blaunch(?:es|ed|ing)?\s+(?:(?:\$\d+[bmk]?|\d+\s*(?:million|billion))\s+)?(?:share|shares|public|equity|debt|notes?|atm|direct|stock|token|coin)\s+offering\b",
    r"\blaunch(?:es|ed|ing)?\s+(?:a\s+|an\s+|the\s+)?(?:tender\s+offer|share\s+buyback|stock\s+offering|notes?\s+offering|debt\s+offering|equity\s+offering|capital\s+raise)\b",
    # Commercial products, consumer apps, services, stores, brands, platforms, product lines (allowing up to 4 descriptive modifiers like 'new satellite bus')
    r"\blaunch(?:es|ed|ing)?\s+(?:[a-z0-9'-]+\s+){0,4}(?:product\s+line|product\s+family|product|products|service|services|platform|platforms|app|apps|application|applications|feature|features|initiative|initiatives|store|stores|brand|brands|program|programs|fund|etf|website|tool|tools|subscription|subscriptions|campaign|campaigns|tier|tiers|solution|solutions|hardware\s+line|bus\s+line)\b",
    # Legal / regulatory investigations
    r"\blaunch(?:es|ed|ing)?\s+(?:[a-z0-9'-]+\s+){0,4}(?:investigation|investigations|inquiry|inquiries|probe|probes|lawsuit|lawsuits|audit|audits|review|proxy\s+fight|takeover\s+bid)\b",
]

AEROSPACE_CONTEXT_TERMS = {
    "rocket", "rockets", "spacecraft", "booster", "boosters", "capsule",
    "orbit", "orbital", "suborbital", "pad", "launchpad", "spaceport",
    "payload", "payloads", "satellite", "satellites", "constellation", "mission",
    "missions", "lift off", "liftoff", "blast off", "countdown", "stage 1", "stage 2",
    "fairing", "electron", "neutron", "falcon", "starship", "vulcan", "new glenn",
    "terran", "h3", "ariane", "antares", "boca chica", "cape canaveral", "vandenberg",
    "wallops", "kennedy space center", "ksc", "space force", "iss", "moon", "lunar",
    "mars", "astronaut", "astronauts", "space flight", "spaceflight"
}

CATALYST_NEGATION_WORDS = [
    "not", "no", "never", "without", "hardly", "barely", "scarcely",
    "don't", "dont", "doesn't", "doesnt", "didn't", "didnt",
    "won't", "wont", "can't", "cant", "cannot", "couldn't", "couldnt",
    "wouldn't", "wouldnt", "shouldn't", "shouldnt", "isn't", "isnt",
    "aren't", "arent", "wasn't", "wasnt", "weren't", "werent",
    "neither", "nor", "rules out", "ruled out", "denies", "denied", "zero"
]

CATALYST_AFFIRMATIVE_IDIOMS = [
    "no doubt", "without doubt", "without a doubt",
    "no question", "without question", "no wonder", "no surprise"
]


def is_catalyst_negated(kw: str, clean_text: str) -> bool:
    """
    Returns True if all occurrences of keyword kw in clean_text are preceded by
    a genuine negation within 0-2 intervening words without breaking punctuation.
    """
    temp_text = clean_text
    for idiom in CATALYST_AFFIRMATIVE_IDIOMS:
        temp_text = re.sub(r'\b' + re.escape(idiom) + r'\b', '__AFFIRMED__', temp_text)

    kw_re = re.compile(r'\b' + re.escape(kw) + r'\b')
    kw_matches = list(kw_re.finditer(temp_text))
    if not kw_matches:
        return False

    neg_words_pattern = r'\b(?:' + '|'.join(re.escape(nw) for nw in CATALYST_NEGATION_WORDS) + r')\b'

    for m in kw_matches:
        start_pos = m.start()
        prefix = temp_text[max(0, start_pos - 50):start_pos]
        neg_search = re.search(neg_words_pattern + r'(?:\s+[a-z0-9\'-]+){0,2}\s*$', prefix)
        if neg_search:
            segment = prefix[neg_search.start():]
            if any(punct in segment for punct in ['.', ';', '!', '?', ',', ':', '-', '—', '(', ')']):
                return False
            continue
        else:
            return False

    return True


def detect_catalysts(
    text: str,
    ticker: Optional[str] = None,
    include_hypothetical: bool = True,
    include_historical: bool = True
) -> List[Dict[str, Any]]:
    """
    Detects all matching market catalysts, decoupling entity mentions from event predicates,
    resolving negation, cancellation, competitor rivalry, and filtering out hypothetical/historical noise.
    Returns a list of dicts sorted by importance hierarchy:
    [{"category": cat, "direction": dir, "importance": imp, "keyword": kw, ...}, ...]
    """
    clean_text = text.lower()
    matches: List[Dict[str, Any]] = []
    seen_categories = set()

    # 1. Detect if the text represents a purely speculative/hypothetical question
    is_hypo = any(re.search(p, clean_text) for p in HYPOTHETICAL_PATTERNS) or (
        clean_text.endswith("?") and any(re.search(rf"\b{w}\b", clean_text) for w in ["what if", "could", "might", "would", "is it possible"])
    )

    # 2. Detect if the text is historical retrospect (e.g. event from years ago)
    is_hist = any(re.search(p, clean_text) for p in HISTORICAL_PATTERNS)

    # Government / contract context, shared by rivalry and contract detection
    has_gov_entity = any(re.search(rf"\b{re.escape(g)}\b", clean_text) for g in GOV_AGENCIES)
    has_contract_noun = any(re.search(rf"\b{re.escape(c)}\b", clean_text) for c in CONTRACT_TERMS)

    # 3. Detect inter-company competitor rivalry (e.g. "NASA selects SpaceX over Rocket Lab", "Rocket Lab beats SpaceX for SDA contract")
    # Rivalry is only scored as GOVERNMENT_CONTRACT when there is agency or contract context.
    winner = None
    defeated = None
    has_award_context = has_gov_entity or has_contract_noun

    # Pattern A: "selects/wins/awarded [winner] over [defeated]"
    m_selects = re.search(r'\b(?:wins?|awarded|selects?|selected|picks?|picked|choos(?:es|ing)|chosen)\s+([a-z0-9\s]+?)\s+(?:over|instead of|against|beating)\s+([a-z0-9\s]+?)(?:\s+(?:for|on|in|to|with)\b|[.,;]|$)', clean_text)
    if m_selects and has_award_context:
        winner = m_selects.group(1).strip()
        defeated = m_selects.group(2).strip()
    elif not m_selects and has_award_context:
        # Pattern B: "[winner] beats/defeats/outcompetes [defeated]".
        # Both sides must name known space companies, so 'beats the street' or 'beats estimates' never qualify.
        m_beats = re.search(r'\b([a-z0-9\s]+?)\s+(?:beats?|defeats?|outcompetes?)\s+([a-z0-9\s]+?)(?:\s+(?:for|on|in|to|with)\b|[.,;]|$)', clean_text)
        if m_beats and _mentions_known_company(m_beats.group(1)) and _mentions_known_company(m_beats.group(2)):
            winner = m_beats.group(1).strip()
            defeated = m_beats.group(2).strip()

    if winner and defeated:
        def _match_phrase(phrase: str, target: Optional[str]) -> bool:
            if not target or not phrase:
                return False
            t = target.lower().strip()
            p = phrase.lower()
            if re.search(r'\b' + re.escape(t) + r'\b', p):
                return True
            for alias in COMPETITOR_ALIASES.get(t, []):
                if re.search(r'\b' + re.escape(alias) + r'\b', p):
                    return True
            return False

        is_target_winner = _match_phrase(winner, ticker)
        is_target_defeated = _match_phrase(defeated, ticker)

        if is_target_winner:
            matches.append({
                "category": "GOVERNMENT_CONTRACT",
                "direction": "BULLISH",
                "importance": "CRITICAL",
                "keyword": f"beat competitor {defeated}"
            })
            seen_categories.add("GOVERNMENT_CONTRACT")
        elif is_target_defeated or not ticker:
            matches.append({
                "category": "GOVERNMENT_CONTRACT",
                "direction": "BEARISH",
                "importance": "CRITICAL",
                "keyword": f"competitor {winner} selected over {defeated}"
            })
            seen_categories.add("GOVERNMENT_CONTRACT")

    # 4. Government contract detection with contextual entity & cancellation decoupling
    has_contract_cancellation = any(re.search(p, clean_text) for p in CONTRACT_CANCELLATION_PATTERNS)
    has_direct_gov_phrase = any(re.search(rf"\b{re.escape(p)}\b", clean_text) for p in [
        "government contract", "defense contract", "sda contract", "military contract", "federal contract"
    ])

    has_partner_cancel = any(re.search(p, clean_text) for p in PARTNERSHIP_CANCELLATION_PATTERNS)
    has_partner_kw = any(re.search(rf"\b{re.escape(kw)}\b", clean_text) for kw in CATALYST_CONFIG["PARTNERSHIP"]["keywords"])

    if "GOVERNMENT_CONTRACT" not in seen_categories:
        is_gov = (
            has_direct_gov_phrase
            or (has_gov_entity and (has_contract_noun or has_contract_cancellation))
            or (has_contract_noun and has_contract_cancellation and not has_partner_cancel and not (has_partner_kw and not has_gov_entity))
        )
        if is_gov:
            if has_contract_cancellation:
                matches.append({
                    "category": "GOVERNMENT_CONTRACT",
                    "direction": "BEARISH",
                    "importance": "CRITICAL",
                    "keyword": "cancels contract"
                })
                seen_categories.add("GOVERNMENT_CONTRACT")
            else:
                matches.append({
                    "category": "GOVERNMENT_CONTRACT",
                    "direction": "BULLISH",
                    "importance": "CRITICAL",
                    "keyword": "government contract"
                })
                seen_categories.add("GOVERNMENT_CONTRACT")

    # 5. Partnership detection with cancellation handling
    if "PARTNERSHIP" not in seen_categories:
        partnership_hits = [kw for kw in CATALYST_CONFIG["PARTNERSHIP"]["keywords"] if re.search(rf"\b{re.escape(kw)}\b", clean_text)]
        has_strong_partnership_kw = any(kw not in WEAK_PARTNERSHIP_KEYWORDS for kw in partnership_hits)
        has_partnership_exclusion = any(re.search(p, clean_text) for p in PARTNERSHIP_EXCLUSION_PATTERNS)
        # 'agreement' / 'partner' alone in a settlement, financing or job-title context is not a commercial partnership
        has_partnership_kw = bool(partnership_hits) and (has_strong_partnership_kw or not has_partnership_exclusion)
        if has_partnership_kw:
            has_partner_cancel = any(re.search(p, clean_text) for p in PARTNERSHIP_CANCELLATION_PATTERNS)
            if has_partner_cancel:
                matches.append({
                    "category": "PARTNERSHIP",
                    "direction": "BEARISH",
                    "importance": "HIGH",
                    "keyword": "partnership cancelled/terminated"
                })
                seen_categories.add("PARTNERSHIP")
            else:
                matches.append({
                    "category": "PARTNERSHIP",
                    "direction": "BULLISH",
                    "importance": "HIGH",
                    "keyword": "partnership"
                })
                seen_categories.add("PARTNERSHIP")

    # 6. FAA Approval detection with denial/grounding handling
    if "FAA_APPROVAL" not in seen_categories:
        has_faa_kw = any(re.search(rf"\b{re.escape(kw)}\b", clean_text) for kw in CATALYST_CONFIG["FAA_APPROVAL"]["keywords"])
        if has_faa_kw:
            if any(re.search(p, clean_text) for p in FAA_DENIAL_PATTERNS):
                matches.append({
                    "category": "FAA_APPROVAL",
                    "direction": "BEARISH",
                    "importance": "HIGH",
                    "keyword": "faa denial/grounding"
                })
                seen_categories.add("FAA_APPROVAL")
            else:
                matches.append({
                    "category": "FAA_APPROVAL",
                    "direction": "BULLISH",
                    "importance": "HIGH",
                    "keyword": "faa approval"
                })
                seen_categories.add("FAA_APPROVAL")

    # 6b. Regulatory (FCC) approval / denial
    if "REGULATORY_APPROVAL" not in seen_categories:
        reg = detect_regulatory_approval(clean_text, ticker)
        if reg:
            matches.append(reg)
            seen_categories.add("REGULATORY_APPROVAL")

    # 7. Technical Milestone detection with test failure handling
    if "TECHNICAL_MILESTONE" not in seen_categories:
        has_milestone_kw = any(re.search(rf"\b{re.escape(kw)}\b", clean_text) for kw in CATALYST_CONFIG["TECHNICAL_MILESTONE"]["keywords"])
        if has_milestone_kw:
            is_fig_exp = any(re.search(p, clean_text) for p in FIGURATIVE_EXPLOSION_PATTERNS)
            exp_failure = any(re.search(p, clean_text) for p in [r"\bexplosion\b", r"\bexplod(es|ed|ing)\b", r"\b(?:blew|blows|blown)\s+up\b"]) and not is_fig_exp
            if any(re.search(p, clean_text) for p in [r"\bfail(ed|ure|s)?\b", r"\banomaly\b"]) or exp_failure:
                matches.append({
                    "category": "TECHNICAL_MILESTONE",
                    "direction": "BEARISH",
                    "importance": "HIGH",
                    "keyword": "milestone test failure"
                })
                seen_categories.add("TECHNICAL_MILESTONE")
            else:
                matches.append({
                    "category": "TECHNICAL_MILESTONE",
                    "direction": "BULLISH",
                    "importance": "MEDIUM",
                    "keyword": "technical milestone"
                })
                seen_categories.add("TECHNICAL_MILESTONE")

    # 8. Match remaining categories from CATALYST_CONFIG
    # Prioritize risk-critical categories (LAUNCH_FAILURE, LAUNCH_DELAY) ahead of generic categories (LAUNCH)
    remaining_categories = [
        cat for cat in ["LAUNCH_FAILURE", "LAUNCH_DELAY", "CAPITAL_RAISE", "ANALYST_DOWNGRADE", "SATELLITE_DEPLOYMENT", "REVENUE", "LAUNCH"]
        if cat in CATALYST_CONFIG and cat not in seen_categories
    ]
    for cat in CATALYST_CONFIG:
        if cat not in seen_categories and cat not in remaining_categories and cat not in ["GOVERNMENT_CONTRACT", "PARTNERSHIP", "FAA_APPROVAL", "REGULATORY_APPROVAL", "TECHNICAL_MILESTONE"]:
            remaining_categories.append(cat)

    for category in remaining_categories:
        if category in seen_categories:
            continue
        # If launch failure, delay, or capital raise was detected, suppress generic bullish LAUNCH
        if category == "LAUNCH" and ("LAUNCH_FAILURE" in seen_categories or "LAUNCH_DELAY" in seen_categories or "CAPITAL_RAISE" in seen_categories):
            continue

        # Suppress bullish REVENUE if earnings report indicates net loss or earnings miss
        if category == "REVENUE" and any(re.search(p, clean_text) for p in EARNINGS_NEGATIVE_PATTERNS):
            continue

        config = CATALYST_CONFIG[category]
        for kw in config["keywords"]:
            # Guard against negated catalyst keywords across all categories
            if is_catalyst_negated(kw, clean_text):
                continue

            # Guard against figurative explosion idioms (e.g. "explosion of demand")
            if category == "LAUNCH_FAILURE" and kw in EXPLOSION_KEYWORDS:
                if any(re.search(p, clean_text) for p in FIGURATIVE_EXPLOSION_PATTERNS):
                    continue

            # Guard against financial stock crashes (e.g. "stock crash after earnings")
            if category == "LAUNCH_FAILURE" and kw in ("crash", "crashed"):
                if any(re.search(p, clean_text) for p in FINANCIAL_CRASH_PATTERNS):
                    continue
                context_text = clean_text
                for noise in COMPANY_NAME_CONTEXT_NOISE:
                    context_text = re.sub(noise, " ", context_text)
                context_terms = AEROSPACE_CONTEXT_TERMS | CRASH_CONTEXT_EXTRA_TERMS
                if not any(re.search(rf"\b{re.escape(term)}\b", context_text) for term in context_terms):
                    continue

            # Guard against analyst equity hold ratings (e.g. "analysts keep hold rating")
            if category == "LAUNCH_DELAY" and kw in ("hold", "launch hold", "countdown hold", "pad hold"):
                if any(re.search(p, clean_text) for p in ANALYST_HOLD_PATTERNS):
                    continue

            # Generic delay words need launch/aerospace context and must not refer to corporate/financial events
            if category == "LAUNCH_DELAY" and kw in GENERIC_DELAY_KEYWORDS:
                if any(re.search(p, clean_text) for p in FINANCIAL_DELAY_PATTERNS):
                    continue
                context_text = clean_text
                for noise in COMPANY_NAME_CONTEXT_NOISE:
                    context_text = re.sub(noise, " ", context_text)
                context_terms = AEROSPACE_CONTEXT_TERMS | DELAY_CONTEXT_EXTRA_TERMS
                if not any(re.search(rf"\b{re.escape(term)}\b", context_text) for term in context_terms):
                    continue

            # Guard against non-aerospace launches and require space context for bare launch verbs
            if category == "LAUNCH":
                if kw in ("launch", "launches", "launching", "launched"):
                    if any(re.search(p, clean_text) for p in NON_AEROSPACE_LAUNCH_PATTERNS):
                        continue
                    if not any(re.search(rf"\b{re.escape(term)}\b", clean_text) for term in AEROSPACE_CONTEXT_TERMS):
                        continue

            kw_pattern = r'\b' + re.escape(kw) + r'\b'
            if re.search(kw_pattern, clean_text):
                matches.append({
                    "category": category,
                    "direction": config["direction"],
                    "importance": config["importance"],
                    "keyword": kw
                })
                seen_categories.add(category)
                break

    # Ensure mutually exclusive launch events: LAUNCH_FAILURE, LAUNCH_DELAY, and CAPITAL_RAISE supersede generic LAUNCH
    if any(m["category"] in ("LAUNCH_FAILURE", "LAUNCH_DELAY", "CAPITAL_RAISE") for m in matches):
        matches = [m for m in matches if m["category"] != "LAUNCH"]

    # 10. Apply hypothetical and historical qualifiers
    final_matches = []
    for m in matches:
        m_copy = dict(m)
        if is_hypo:
            m_copy["is_hypothetical"] = True
            m_copy["importance"] = "LOW"
        if is_hist:
            m_copy["is_historical"] = True
            m_copy["importance"] = "LOW"

        if is_hypo and not include_hypothetical:
            continue
        if is_hist and not include_historical:
            continue
        final_matches.append(m_copy)

    # 11. Sort by:
    # 1) Importance hierarchy (CRITICAL first, then HIGH, etc.)
    # 2) Polar risk on tie (BEARISH before BULLISH)
    # 3) Specificity on tie (longer keyword first)
    final_matches.sort(
        key=lambda c: (
            IMPORTANCE_RANK.get(c["importance"], 99),
            0 if c["direction"] == "BEARISH" else 1,
            -len(c.get("keyword", ""))
        )
    )
    return final_matches


def detect_catalyst(text: str, ticker: Optional[str] = None) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Detect highest-priority market catalyst in the text based on importance hierarchy.
    Excludes hypothetical or historical retrospective statements from actionable alerts.
    Returns (catalyst_category, direction, importance)
    """
    all_cats = detect_catalysts(text, ticker=ticker, include_hypothetical=False, include_historical=False)
    if not all_cats:
        return None, None, None
    top = all_cats[0]
    return top["category"], top["direction"], top["importance"]


# Sentiment prior implied by a detected catalyst, by importance (sign comes from the catalyst direction)
CATALYST_SENTIMENT_PRIOR = {"CRITICAL": 0.60, "HIGH": 0.40}
CATALYST_OVERRIDE_CONFIDENCE = {"CRITICAL": 0.80, "HIGH": 0.70}
# Generic LAUNCH fires on any launch mention (including routine schedules), so it only affects weighting
CATALYST_RECONCILE_EXCLUDED = {"LAUNCH"}


def reconcile_sentiment_with_catalyst(
    score: float,
    label: str,
    confidence: float,
    catalyst: Optional[Dict[str, Any]]
) -> Tuple[float, str, float]:
    """
    Aligns a classifier sentiment with the top detected catalyst of the same text.

    Only CRITICAL/HIGH catalysts that are not hypothetical, historical or generic LAUNCH take part:
      - Classifier NEUTRAL: the catalyst prior (+/-0.60 CRITICAL, +/-0.40 HIGH) replaces the score.
      - Classifier opposite to the catalyst: score becomes the average of classifier and prior.
      - Classifier already agrees: unchanged.
    This keeps e.g. a 'prices $500M convertible notes offering' headline that FinBERT reads as neutral
    from being amplified as a neutral item by the catalyst importance weight.
    Returns (score, label, confidence).
    """
    if not catalyst:
        return score, label, confidence
    importance = catalyst.get("importance")
    direction = catalyst.get("direction")
    if importance not in CATALYST_SENTIMENT_PRIOR or direction not in ("BULLISH", "BEARISH"):
        return score, label, confidence
    if catalyst.get("is_hypothetical") or catalyst.get("is_historical"):
        return score, label, confidence
    if catalyst.get("category") in CATALYST_RECONCILE_EXCLUDED:
        return score, label, confidence

    sign = 1.0 if direction == "BULLISH" else -1.0
    prior = sign * CATALYST_SENTIMENT_PRIOR[importance]

    if label == "NEUTRAL":
        new_score = prior
        new_conf = CATALYST_OVERRIDE_CONFIDENCE[importance]
    elif (score > 0) != (sign > 0):
        new_score = (score + prior) / 2.0
        new_conf = min(confidence, CATALYST_OVERRIDE_CONFIDENCE[importance])
    else:
        return score, label, confidence

    new_score = round(max(-1.0, min(1.0, new_score)), 3)
    if new_score >= 0.20:
        new_label = "BULLISH"
    elif new_score <= -0.20:
        new_label = "BEARISH"
    else:
        new_label = "NEUTRAL"
    return new_score, new_label, round(new_conf, 2)


def normalize_headline_for_dedup(title: str) -> str:
    """Headline key for syndicated copies: drops the trailing ' - Publisher' suffix, case and punctuation."""
    t = (title or "").strip()
    t = re.sub(r"\s+[-–—|]\s+[^-–—|]{2,60}$", "", t)
    t = re.sub(r"[^\w\s]", " ", t.lower())
    return re.sub(r"\s+", " ", t).strip()


# Headlines whose subject is the share price itself ("Stock Falls 4.9% - Here's What Happened", "hits 52-week low").
# They restate a move that already happened (~1/3 of ASTS headlines in Oct-2026), so they carry no new information
# and pull the news pillar towards yesterday's price action.
_PRICE_MOVE_VERBS = (
    r"falls?|fell|drops?|dropped|sinks?|sank|slides?|slid|slips?|slipped|slumps?|slumped|tumbles?|tumbled|"
    r"plunges?|plunged|plummets?|plummeted|crash(?:es|ed)?|dips?|dipped|declines?|declined|sheds?|"
    r"jumps?|jumped|soars?|soared|surges?|surged|rall(?:y|ies|ied)|climbs?|climbed|rises?|rose|"
    r"spikes?|spiked|skyrockets?|skyrocketed|pops?|popped|gains?|gained|moved (?:up|down)(?: by)?|(?:is |are )?(?:down|up)"
)
_PRICE_MOVE_ING = (
    r"falling|dropping|sinking|sliding|slipping|slumping|tumbling|plunging|plummeting|crashing|dipping|declining|"
    r"jumping|soaring|surging|rallying|climbing|rising|spiking|skyrocketing|popping|gaining|moving (?:higher|lower)"
)
PRICE_RECAP_PATTERNS = [
    re.compile(rf"\b(?:{_PRICE_MOVE_VERBS})\s+(?:by\s+)?(?:more than |over |nearly |almost |as much as |about |another )?\d+(?:\.\d+)?\s?%", re.I),
    re.compile(r"\b(?:hits?|sinks? to|falls? to|touches|at|reaches|new)\s+(?:a\s+)?(?:new\s+)?(?:52|fifty-two)[- ]week (?:low|high)\b", re.I),
    re.compile(r"\b(?:hits?|sinks? to|falls? to|touches|at|reaches|new)\s+(?:a\s+)?(?:new\s+)?(?:12|twelve)[- ]month (?:low|high)\b", re.I),
    re.compile(r"\bcloses at \$?\d", re.I),
    re.compile(r"\bstock price (?:down|up)\b", re.I),
    re.compile(r"\bwhy (?:is |are )?.{0,60}?\b(?:stock|shares)\b.{0,25}?\b(?:falling|rising|soaring|sinking|sliding|dropping|plunging|jumping|surging|tumbling|climbing|down|up)\b", re.I),
    # v2.2.4: the move without a percentage, dated to the session ("SpaceX Shares Drop Wednesday: What's Going On?")
    re.compile(rf"\b(?:stocks?|shares)\s+(?:(?:is|are)\s+)?(?:{_PRICE_MOVE_VERBS}|{_PRICE_MOVE_ING})\s+(?:on\s+)?(?:monday|tuesday|wednesday|thursday|friday|today|this week|in (?:early|midday|late|afternoon|morning) trading)\b", re.I),
    # v2.2.4: "X Stock Premarket Today: SPCX Falls As ...", "Shares Slide in After-Hours Trading"
    re.compile(rf"\b(?:pre-?market|after-?hours|midday|intraday)\b.{{0,40}}?\b(?:{_PRICE_MOVE_VERBS})\b", re.I),
    re.compile(rf"\b(?:{_PRICE_MOVE_VERBS})\b.{{0,40}}?\b(?:pre-?market|after-?hours)\b", re.I),
    # v2.2.4: the move followed by "What's going on / Here's what happened / Here's why"
    re.compile(rf"\b(?:stocks?|shares)\b.{{0,30}}?\b(?:{_PRICE_MOVE_VERBS})\b.{{0,40}}?(?:what'?s going on|here'?s what happened|here'?s why|what happened)\b", re.I),
]
# A percentage move right after these nouns is a business metric ("Revenue Jumps 40%"), not the share price
_METRIC_NOUNS = re.compile(
    r"\b(?:revenue|revenues|sales|earnings|eps|profit|profits|income|margin|margins|backlog|bookings|subscribers|"
    r"users|guidance|cash|deliveries|orders|launches|production|output|demand|loss|losses)\s*$", re.I)
# "Could Soar by 73%", "How Shares Can Rise 70%": an analyst projection, not a move that happened
_PROJECTION_WORDS = re.compile(r"\b(?:could|can|may|might|will|would|to|set to|poised to)\s*$", re.I)


def is_price_recap_headline(title: str) -> bool:
    """True when the headline reports the share-price move itself rather than news about the company."""
    text = re.sub(r"\s+[-–—|]\s+[^-–—|]{2,60}$", "", (title or "").strip())  # drop ' - Publisher'
    for pat in PRICE_RECAP_PATTERNS:
        for m in pat.finditer(text):
            prefix = text[:m.start()]
            if pat is PRICE_RECAP_PATTERNS[0] and (_METRIC_NOUNS.search(prefix) or _PROJECTION_WORDS.search(prefix)):
                continue
            return True
    return False


def calculate_news_score(
    news_items: List[Any],
    analysis_timestamp: Optional[datetime] = None,
    half_life_hours: Optional[float] = None
) -> Dict[str, Any]:
    """
    Computes aggregated News Score (0 to 100) from recent news articles.

    - Filters articles by settings.NEWS_MIN_RELEVANCE (default 0.40).
    - Deduplicates syndicated copies of one headline (Yahoo/Motley Fool/Globe and Mail...), keeping the most
      confident copy, so one story counts once however many outlets carry it.
    - Opinion-only polarity: the score is the weighted mean sentiment of BULLISH/BEARISH headlines. NEUTRAL
      headlines (~60% of the feed) carry no direction and would pull every ticker towards 50; they still count
      in total_news. Same rule as the social pillar.
    - Recency decay with half-life settings.NEWS_HALF_LIFE_HOURS, recalculated against analysis_timestamp.
    - Evidence shrinkage: the polarity is pulled towards 50 until the opinionated headlines add up to
      settings.NEWS_MIN_OPINION_EVIDENCE (sum of recency x importance weights, ~fresh headlines). Without the
      neutral headlines diluting it, a single stale headline would otherwise set the whole pillar.
    Returns news_score = None when no relevant opinionated headline exists (adaptive weight normalization).
    """
    empty = {
        "news_score": None,
        "total_news": 0,
        "opinion_news_count": 0,
        "duplicate_news_count": 0,
        "bullish_news_pct": 0.0,
        "bearish_news_pct": 0.0
    }
    if not news_items:
        return empty

    if analysis_timestamp is None:
        analysis_timestamp = datetime.now(timezone.utc)
    if half_life_hours is None:
        half_life_hours = getattr(settings, "NEWS_HALF_LIFE_HOURS", 12.0)

    min_rel = getattr(settings, "NEWS_MIN_RELEVANCE", 0.40)
    relevant_items = [
        item for item in news_items
        if getattr(item, "relevance_score", 1.0) is None or getattr(item, "relevance_score", 1.0) >= min_rel
    ]
    if not relevant_items:
        return empty

    # Keep one copy per headline: highest classifier confidence, then the most recent
    unique: Dict[str, Any] = {}
    for idx, item in enumerate(relevant_items):
        key = normalize_headline_for_dedup(getattr(item, "title", "") or "") or f"__item_{idx}"
        current = unique.get(key)
        if current is None:
            unique[key] = item
            continue
        rank = lambda x: (getattr(x, "sentiment_confidence", None) or 0.0, getattr(x, "published_at", None) or datetime.min)
        try:
            if rank(item) > rank(current):
                unique[key] = item
        except TypeError:
            # Mixed naive/aware datetimes: compare confidence only
            if rank(item)[0] > rank(current)[0]:
                unique[key] = item
    unique_items = list(unique.values())
    n_total = len(unique_items)

    total_weight = 0.0
    weighted_sentiment_sum = 0.0
    evidence = 0.0
    bull_cnt = 0
    bear_cnt = 0

    exclude_recaps = getattr(settings, "NEWS_EXCLUDE_PRICE_RECAPS", True)
    recap_cnt = 0
    for item in unique_items:
        label = getattr(item, 'sentiment_label', None)
        if (exclude_recaps and label in ("BULLISH", "BEARISH") and not getattr(item, "catalyst", None)
                and is_price_recap_headline(getattr(item, "title", "") or "")):
            # Restates the price move; headlines that also name a catalyst keep their direction
            recap_cnt += 1
            continue
        if label == "BULLISH":
            bull_cnt += 1
        elif label == "BEARISH":
            bear_cnt += 1
        else:
            continue

        # Importance weighting multiplier
        imp_mult = 1.0
        if getattr(item, 'catalyst_importance', None) == "CRITICAL":
            imp_mult = 2.0
        elif getattr(item, 'catalyst_importance', None) == "HIGH":
            imp_mult = 1.5

        pub_at = getattr(item, "published_at", None)
        if pub_at is not None:
            rec_w = calculate_recency_weight(pub_at, reference_now=analysis_timestamp, half_life_hours=half_life_hours)
        else:
            rec_w = getattr(item, "recency_weight", 1.0) or 1.0

        rel_score = getattr(item, 'relevance_score', 1.0) if getattr(item, 'relevance_score', 1.0) is not None else 1.0
        conf_score = getattr(item, 'sentiment_confidence', 1.0) if getattr(item, 'sentiment_confidence', 1.0) is not None else 1.0
        w = rel_score * rec_w * conf_score * imp_mult

        total_weight += w
        weighted_sentiment_sum += getattr(item, 'sentiment_score', 0.0) * w
        evidence += rec_w * imp_mult

    news_score = None
    raw_score = None
    if total_weight > 0:
        norm_sent = weighted_sentiment_sum / total_weight
        raw_score = 50.0 + (50.0 * norm_sent)
        min_evidence = getattr(settings, "NEWS_MIN_OPINION_EVIDENCE", 2.0)
        credibility = min(1.0, evidence / min_evidence) if min_evidence > 0 else 1.0
        news_score = max(0.0, min(100.0, round(50.0 + (raw_score - 50.0) * credibility, 1)))

    return {
        "news_score": news_score,
        "total_news": n_total,
        "news_polarity_raw": round(raw_score, 1) if raw_score is not None else None,
        "news_evidence": round(evidence, 2),
        "opinion_news_count": bull_cnt + bear_cnt,
        "price_recap_news_count": recap_cnt,
        "duplicate_news_count": len(relevant_items) - n_total,
        "bullish_news_pct": round(100.0 * bull_cnt / n_total, 1),
        "bearish_news_pct": round(100.0 * bear_cnt / n_total, 1)
    }
