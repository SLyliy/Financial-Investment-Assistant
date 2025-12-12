import random
import re
from typing import Dict, Any, List, Optional

# ----------------------------------------
# ASSET DEFINITIONS
# ----------------------------------------
ASSET_CHIPS = [
    {"key": "gold", "label": "Gold", "icon": "🟡"},
    {"key": "bitcoin", "label": "Bitcoin", "icon": "₿"},
    {"key": "ethereum", "label": "Ethereum", "icon": "Ξ"},
    {"key": "us stocks", "label": "US Stocks", "icon": "📈"},
    {"key": "indices", "label": "Indices", "icon": "🌍"},
]

# ----------------------------------------
# RESPONSE TEMPLATES
# ----------------------------------------
RESPONSE1_TEMPLATES = [
    # V1
    "I understand your question. Before I can interpret it in a healthier way for you, let’s first take a look at the overall market environment.\nIf you’re ready, we can go through it step by step.",
    # V2
    "I see what you’re asking. To frame this properly, it will help to quickly review some key market signals first.\nShall we begin?",
    # V3
    "This is an important question. Before I answer, let’s briefly look at what’s currently happening in the market so that the interpretation makes more sense.\nAre you ready?",
    # V4
    "I’ve picked up your question. To give you a clearer perspective, I’d first like to take a quick look at the overall market environment.\nShall we go through it together?",
]

# Response1.1 prompt (ambiguous/unstructured with buttons)
RESPONSE1_1_PROMPT = (
    "You’ve asked a broad market-related question, which is totally fine.\n"
    "To give you a clearer perspective, could you first choose which area you’re most interested in?"
)

SOCIAL_EXPLANATION_TEMPLATES = [
    # V1
    "Safeguard uses a score that evaluates these discussions based on both intensity and emotional tone.",
    # V2
    "At this stage, Safeguard proceeds using a dedicated score that summarizes social media discussions within a single framework.",
    # V3
    "The Safeguard Social Media Score considers not only the volume of conversations, but also their tone.",
    # V4
    "This assessment is based on the score Safeguard uses to make sense of social discussions.",
    # V5
    "Here, Safeguard relies on a score designed to help interpret social media activity more clearly.",
]

# ----------------------------------------
# HELPERS
# ----------------------------------------
def _normalize(text: str) -> str:
    return text.lower().strip()


def _ambiguous_or_unstructured_(text: str) -> bool:
    """
    Ambiguous if: empty, greeting-like, or very short without alphanumerics.
    Asset-only detection handled separately (single-asset → Response1.1 in main flow).
    """
    lowered = _normalize(text)
    # --- Need to replace 硬编码 ---
    greetings = ["hello", "hi", "hey", "what can you do", "help", "???", "what is this", "what do you do"]

    if not lowered:
        return True

    if lowered in greetings:
        return True

    # Very short with no alphanumerics (punctuation only, etc.)
    if len(lowered.split()) <= 2 and not re.search(r"[A-Za-z0-9]", lowered):
        return True

    return False


def _extract_asset(text: str) -> Optional[str]:
    """
    Strict asset extraction using word boundaries; falls back to simple fuzzy.
    """
    lowered = _normalize(text)
    for chip in ASSET_CHIPS:
        key = re.escape(chip["key"])
        label = re.escape(chip["label"].lower())
        if re.search(rf"\b{key}\b", lowered) or re.search(rf"\b{label}\b", lowered):
            return chip["label"]

    # simple fuzzy: allow 1-2 char differences
    def similar(a: str, b: str) -> bool:
        if abs(len(a) - len(b)) > 2:
            return False
        diff = sum(x != y for x, y in zip(a, b))
        return diff <= 2

    for chip in ASSET_CHIPS:
        if similar(lowered, chip["key"]) or similar(lowered, chip["label"].lower()):
            return chip["label"]
    return None

# ----------------------------------------
# BUILDERS
# ----------------------------------------
def _build_response1(include_assets: bool) -> Dict[str, Any]:
    template = RESPONSE1_1_PROMPT if include_assets else random.choice(RESPONSE1_TEMPLATES)
    payload: Dict[str, Any] = {
        "success": True,
        "source": "rule_based_v1",
        "type": "response1_1_select_asset" if include_assets else "response1_context_only",
        "reply": template,
    }
    if include_assets:
        payload["assets"] = ASSET_CHIPS
    return payload


def _mock_social_card(asset: str) -> Dict[str, Any]:
    # --- Need to replace 硬编码 ---
    return {"asset": asset, "score": 68, "tone": "Positive", "intensity": "High"}


def _mock_news(asset: str) -> List[str]:
    # --- Need to replace 硬编码 ---
    return [
        f"{asset} sees strong institutional inflows today",
        "ETF activity pushes sentiment higher",
        "Market uncertainty drives volatility across the sector",
    ]


def _build_response2(asset: str) -> Dict[str, Any]:
    opener = f"Great — let’s take a look at what the social environment around {asset} looks like today."
    # --- Need to replace 硬编码 ---
    return {
        "success": True,
        "source": "rule_based_v1",
        "type": "response2_asset_overview",
        "asset": asset,
        "reply": opener,
        "social_explanation": random.choice(SOCIAL_EXPLANATION_TEMPLATES),
        "social_card": _mock_social_card(asset),
        "news_intro": "To understand what may be influencing this sentiment, here are today’s relevant headlines.",
        "news": _mock_news(asset),
        "cta": "Shall we take one more step?",
    }

# ----------------------------------------
# MAIN ENTRY
# ----------------------------------------
def generate_chat_reply_new(messages: List[Dict[str, str]]) -> Optional[Dict[str, Any]]:
    """
    Flow (latest user message):
    1) If contains asset -> Response2.
    2) Else if ambiguous -> Response1.1 (with buttons).
    3) Else -> Response1 (no buttons).
    """
    if not messages:
        return _build_response1(include_assets=True)

    user_messages = [m for m in messages if m.get("role") == "user"]
    if not user_messages:
        return _build_response1(include_assets=True)

    last_msg = user_messages[-1].get("content", "") or ""
    asset = _extract_asset(last_msg)

    # Primary flow: asset > ambiguous > context
    if asset:
        return _build_response2(asset)

    if _ambiguous_or_unstructured_(last_msg):
        return _build_response1(include_assets=True)

    return _build_response1(include_assets=False)
