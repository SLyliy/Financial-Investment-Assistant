import random
import re
from typing import Dict, Any, List, Optional

ASSET_CHIPS = [
    {"key": "gold", "label": "Gold"},
    {"key": "bitcoin", "label": "Bitcoin"},
    {"key": "ethereum", "label": "Ethereum"},
    {"key": "us stocks", "label": "US Stocks"},
    {"key": "indices", "label": "Indices"},
]

RESPONSE1_TEMPLATES = [
    "Thanks for your question. Before we dive into anything specific, let’s first choose the market or asset you’re interested in.\nThis helps us build a clear and useful starting point.",
    "Great. To get started, tell me which market you want to explore. Pick one from below.",
    "I can definitely help with that.\nBut markets are wide, so let’s narrow things down. Choose a category below and I’ll walk you through what’s happening.",
    "To give you meaningful insights, we need a focus point first.\nSelect one of the market areas below and we’ll build the picture step by step.",
]

SOCIAL_EXPLANATION_TEMPLATES = [
    "Safeguard’s social score reflects both how intensely people are talking about this asset and whether the tone is optimistic or fearful.",
    "This score combines discussion volume with emotional tone to show how the market feels today.",
    "It blends how much people are talking about the asset and the mood behind those discussions.",
    "We calculate this score by measuring the level of activity around the asset and analyzing whether the conversations lean positive, negative or neutral.",
    "This gives you a quick snapshot of today’s market mood.",
]


def _normalize(text: str) -> str:
    return text.lower().strip()


def _has_greeting_or_ambiguous(text: str) -> bool:
    greetings = ["hello", "hi", "hey", "what can you do", "what do you do", "help", "???", "what can this app do"]
    lowered = _normalize(text)
    if not lowered:
        return True
    if any(g in lowered for g in greetings):
        return True
    if len(lowered.split()) <= 2 and not re.search(r"[A-Za-z0-9]", lowered):
        return True
    return False


def _extract_asset(text: str) -> Optional[str]:
    lowered = _normalize(text)
    for chip in ASSET_CHIPS:
        if chip["key"] in lowered or chip["label"].lower() in lowered:
            return chip["label"]
    return None


def _build_response1() -> Dict[str, Any]:
    template = random.choice(RESPONSE1_TEMPLATES)
    return {
        "success": True,
        "source": "rule_based_v1",
        "type": "select_asset",
        "reply": template,
        "assets": ASSET_CHIPS,
    }


def _mock_social_card(asset: str) -> Dict[str, Any]:
    # Simple deterministic mock to keep the response predictable
    return {
        "asset": asset,
        "score": 68,
        "tone": "Positive",
        "intensity": "High",
    }


def _mock_news(asset: str) -> List[str]:
    return [
        f"{asset} sees strong institutional inflows today",
        "ETF activity pushes sentiment higher",
        "Market uncertainty drives volatility across the sector",
    ]


def _build_response2(asset: str) -> Dict[str, Any]:
    opener = f"Great — let’s take a look at what the social environment around {asset} looks like today."
    explanation = random.choice(SOCIAL_EXPLANATION_TEMPLATES)
    news_lead = "To understand what may be influencing this sentiment, here are today’s relevant headlines."

    return {
        "success": True,
        "source": "rule_based_v1",
        "type": "asset_overview",
        "asset": asset,
        "reply": opener,
        "social_explanation": explanation,
        "social_card": _mock_social_card(asset),
        "news_intro": news_lead,
        "news": _mock_news(asset),
    }


def generate_chat_reply_new(messages: List[Dict[str, str]]) -> Optional[Dict[str, Any]]:
    """
    Rule-based reply builder for the landing chat experience.
    Returns a structured payload if a rule matches; otherwise None.
    """
    if not messages:
        return _build_response1()

    # Grab the latest user message
    user_messages = [m for m in messages if m.get("role") == "user"]
    if not user_messages:
        return _build_response1()

    last_user = user_messages[-1].get("content", "") or ""
    asset = _extract_asset(last_user)

    # Response 1 triggers: first message, greetings/ambiguous, no asset context
    if len(user_messages) == 1 or _has_greeting_or_ambiguous(last_user) or not asset:
        return _build_response1()

    # Response 2 triggers: asset mentioned without a concrete question
    if asset and ("?" not in last_user and len(last_user.split()) <= 6):
        return _build_response2(asset)

    # Fallback to None -> let the upstream model handle free-form questions
    return None
