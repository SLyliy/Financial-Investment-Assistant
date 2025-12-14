import random
import re
from typing import Any, Dict, List, Optional

# ----------------------------------------
# ASSET DEFINITIONS
# ----------------------------------------
ASSET_CHIPS = [
    {"key": "gold", "label": "Gold", "icon": "G"},
    {"key": "bitcoin", "label": "Bitcoin", "icon": "B"},
    {"key": "ethereum", "label": "Ethereum", "icon": "E"},
    {"key": "us stocks", "label": "US Stocks", "icon": "S"},
    {"key": "indices", "label": "Indices", "icon": "I"},
]

# ----------------------------------------
# RESPONSE TEMPLATES
# ----------------------------------------
RESPONSE1_TEMPLATES = [
    # V1
    "I understand your question. Before I can interpret it in a healthier way for you, let's first take a look at the overall market environment.\nIf you're ready, we can go through it step by step.",
    # V2
    "I see what you're asking. To frame this properly, it will help to quickly review some key market signals first.\nShall we begin?",
    # V3
    "This is an important question. Before I answer, let's briefly look at what's currently happening in the market so that the interpretation makes more sense.\nAre you ready?",
    # V4
    "I've picked up your question. To give you a clearer perspective, I'd first like to take a quick look at the overall market environment.\nShall we go through it together?",
]

# Response1.1 prompt (ambiguous/unstructured with buttons)
RESPONSE1_1_PROMPT = (
    "You've asked a broad market-related question, which is totally fine.\n"
    "To give you a clearer perspective, could you first choose which area you're most interested in?"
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

# --- NEW: Response 3~6 hardcoded templates (as per your slides) ---
RESPONSE3_NEWS_TRANSITION_OPTIONS = [
    # Option 1
    "This score reflects the general market sentiment. Let's now review the news that is shaping this sentiment together.",
    # Option 2
    "The sentiment we see here may not be sufficient on its own. Let's quickly review the news together to complete the context.",
    # Option 3
    "Market sentiment appears to be forming in this direction. To understand what's behind it, we can move to the news section.",
    # Option 4
    "This chart provides a framework. Shall we complete that framework by reviewing the related news together?",
    # Option 5
    "Let's now review the news driving this sentiment together.",
]

RESPONSE4_INVITE_CHART_MESSAGE = (
    "These kinds of social dynamics can sometimes indicate periods where price behavior may be influenced "
    "by perception rather than fundamentals."
)
RESPONSE4_INVITE_CHART_CTA = "Would you like to see how this is reflected on the chart?"

RESPONSE5_ENCOURAGE_PROFILE_OPTIONS = [
    # Option 1
    "Same information can be interpreted differently by different people.\n"
    "To present the content more clearly, we'd like to briefly understand your perspective.",
    # Option 2
    "To place the content in better context, we can gather a bit of information about your approach.",
    # Option 3
    "This application aims to present information through different perspectives rather than a single view.\n"
    "You can create a short profile to enable this.",
    # Option 4
    "Understanding your preferences and approach briefly can help us present the content more appropriately.",
    # Option 5
    "You can create a short profile so the content can be presented in a way that fits you better.",
]

RESPONSE6_PROFILE_STAGE_MESSAGE = (
    "At this stage, the user answers a set of questions designed to build their profile.\n"
    "These questions aim to understand the user's risk perception and behavioral tendencies.\n\n"
    "Based on the responses, the user is categorized as:\n"
    "low risk-inclined, moderate risk-inclined, or high risk-inclined.\n\n"
    "This categorization:\n"
    "- Does not make decisions,\n"
    "- Is used solely to present content in a more relevant way."
)

# ----------------------------------------
# HELPERS
# ----------------------------------------
def _normalize(text: str) -> str:
    return text.lower().strip()


def _ambiguous_or_unstructured_(text: str) -> bool:
    """
    Ambiguous if: empty, greeting-like, or very short without alphanumerics.
    Asset-only detection handled separately (single-asset -> Response1.1 in main flow).
    """
    lowered = _normalize(text)
    greetings = ["hello", "hi", "hey", "what can you do", "help", "???"]

    if lowered in greetings:
        return True

    # Very short with no alphanumerics (punctuation only, etc.)
    if len(lowered.split()) <= 2:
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


# --- NEW: infer stage(state) from history (by assistant last reply text) ---
def _infer_stage_from_history(messages: List[Dict[str, str]]) -> str:
    """
    Stages:
      HOME_INIT -> NEED_TAG -> SOCIAL_CONTEXT -> TO_NEWS -> INVITE_CHART -> ENCOURAGE_PROFILE -> PROFILE_QA
    Since you don't persist state elsewhere, we infer it from the last assistant reply content.
    """
    assistant_msgs = [m for m in messages if m.get("role") == "assistant"]
    if not assistant_msgs:
        return "HOME_INIT"

    last_a = _normalize(assistant_msgs[-1].get("content", "") or "")

    # profile stage
    if "answers a set of questions designed to build their profile" in last_a:
        return "PROFILE_QA"

    # encourage profile
    if "create a short profile" in last_a or "understanding your preferences" in last_a:
        return "ENCOURAGE_PROFILE"

    # invite chart
    if "reflected on the chart" in last_a or "would you like to see how this is reflected on the chart" in last_a:
        return "INVITE_CHART"

    # transition to news
    if "review the news" in last_a or "move to the news section" in last_a:
        return "TO_NEWS"

    # social context (response2)
    if "social environment around" in last_a or "social media score" in last_a:
        return "SOCIAL_CONTEXT"

    # need tag (response1.1)
    if "choose which area you're most interested in" in last_a:
        return "NEED_TAG"

    # otherwise
    return "HOME_INIT"


def _infer_last_asset_from_history(messages: List[Dict[str, str]]) -> Optional[str]:
    """
    Try to find the most recent asset mentioned, in either user msgs or assistant msgs.
    """
    # 1) search from latest to oldest in user messages
    for m in reversed(messages):
        content = m.get("content", "") or ""
        asset = _extract_asset(content)
        if asset:
            return asset

    # 2) try parse assistant response2 opener: "... around {asset} ..."
    assistant_msgs = [m for m in messages if m.get("role") == "assistant"]
    for m in reversed(assistant_msgs):
        txt = m.get("content", "") or ""
        match = re.search(r"around\s+([A-Za-z ]+)\s+looks like today", txt, re.IGNORECASE)
        if match:
            guess = match.group(1).strip()
            normalized = _extract_asset(guess)
            return normalized or guess

    return None


def _is_affirm(text: str) -> bool:
    lowered = _normalize(text)
    return lowered in ["yes", "y", "sure", "ok", "okay", "let's go", "go", "proceed", "show", "show chart", "continue"]


def _is_decline(text: str) -> bool:
    lowered = _normalize(text)
    return lowered in ["no", "n", "not now", "later", "skip", "don't", "dont"]


# ----------------------------------------
# BUILDERS
# ----------------------------------------
def _build_response1(unclear: bool) -> Dict[str, Any]:
    # --- Need to replace 硬编码 ---
    template = RESPONSE1_1_PROMPT if unclear else random.choice(RESPONSE1_TEMPLATES)
    payload: Dict[str, Any] = {
        "success": True,
        "source": "rule_based_v1",
        "type": "response1_1_select_asset" if unclear else "response1_context_only",
        "reply": template,
    }
    if unclear:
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
    opener = f"Great - let's take a look at what the social environment around {asset} looks like today."
    # --- Need to replace 硬编码 ---
    return {
        "success": True,
        "source": "rule_based_v1",
        "type": "response2_asset_overview",
        "asset": asset,
        "reply": opener,
        "social_explanation": random.choice(SOCIAL_EXPLANATION_TEMPLATES),
        "social_card": _mock_social_card(asset),
        "news_intro": "To understand what may be influencing this sentiment, here are today's relevant headlines.",
        "news": _mock_news(asset),
        "cta": "Shall we take one more step?",
    }


# --- NEW builders: Response 3~6 ---
def _build_response3_to_news(asset: Optional[str]) -> Dict[str, Any]:
    msg = random.choice(RESPONSE3_NEWS_TRANSITION_OPTIONS)
    # --- Need to replace 硬编码 ---
    payload: Dict[str, Any] = {
        "success": True,
        "source": "rule_based_v1",
        "type": "response3_transition_to_news",
        "reply": msg,
    }
    if asset:
        payload["asset"] = asset
    return payload


def _build_response4_invite_chart(asset: Optional[str]) -> Dict[str, Any]:
    # --- Need to replace 硬编码 ---
    payload: Dict[str, Any] = {
        "success": True,
        "source": "rule_based_v1",
        "type": "response4_invite_chart",
        "reply": RESPONSE4_INVITE_CHART_MESSAGE,
        "cta": RESPONSE4_INVITE_CHART_CTA,
    }
    if asset:
        payload["asset"] = asset
    return payload


def _build_response4_show_chart(asset: Optional[str]) -> Dict[str, Any]:
    # --- Need to replace 硬编码 ---
    payload: Dict[str, Any] = {
        "success": True,
        "source": "rule_based_v1",
        "type": "response4_chart_displayed_mock",
        "reply": "Okay - here's how this context can be reflected on the chart (mock view).",
        "chart": {
            "asset": asset or "Unknown",
            "overlays_applied": True,
            "notes": [
                "Overlay: sentiment intensity band (mock)",
                "Overlay: volatility highlight (mock)",
            ],
        },
    }
    if asset:
        payload["asset"] = asset
    return payload


def _build_response5_encourage_profile() -> Dict[str, Any]:
    # --- Need to replace 硬编码 ---
    return {
        "success": True,
        "source": "rule_based_v1",
        "type": "response5_encourage_profile",
        "reply": random.choice(RESPONSE5_ENCOURAGE_PROFILE_OPTIONS),
        "cta": "Would you like to create a short profile now?",
        "actions": [
            {"key": "start_profile", "label": "Create Profile"},
            {"key": "skip_profile", "label": "Not Now"},
        ],
    }


def _build_response6_profile_stage() -> Dict[str, Any]:
    # --- Need to replace 硬编码 ---
    return {
        "success": True,
        "source": "rule_based_v1",
        "type": "response6_profile_creation_stage",
        "reply": RESPONSE6_PROFILE_STAGE_MESSAGE,
        "next_question": {
            "id": "q1",
            "text": "In general, how do you feel about short-term price swings?",
            "options": ["Uncomfortable", "Neutral", "Comfortable"],
        },
    }


# ----------------------------------------
# MAIN ENTRY
# ----------------------------------------
def generate_chat_reply_new(messages: List[Dict[str, str]]) -> Optional[Dict[str, Any]]:
    """
    State machine routing (no external storage).
    We infer stage from the last assistant message.
    """
    if not messages:
        return _build_response1(unclear=True)

    user_messages = [m for m in messages if m.get("role") == "user"]
    if not user_messages:
        return _build_response1(unclear=True)

    last_msg = user_messages[-1].get("content", "") or ""
    asset = _extract_asset(last_msg)

    is_first_user_turn = len(user_messages) == 1
    stage = _infer_stage_from_history(messages)
    last_asset = _infer_last_asset_from_history(messages)

    # -----------------------------
    # 1) First user turn logic
    # -----------------------------
    if is_first_user_turn:
        # If ambiguous -> Response 1.1 with chips
        if _ambiguous_or_unstructured_(last_msg):
            return _build_response1(unclear=True)

        # Otherwise -> Response 1 (context-only)
        return _build_response1(unclear=False)

    # -----------------------------
    # 2) Non-first turns: stage-based routing
    # -----------------------------
    # If user provides asset at any time -> prioritize Response 2
    if asset:
        return _build_response2(asset)

    # If stage indicates we still need a tag, keep asking with chips
    if stage in ["HOME_INIT", "NEED_TAG"]:
        # If user is still vague/unstructured, force chips again
        if _ambiguous_or_unstructured_(last_msg) or len(_normalize(last_msg).split()) <= 3:
            return _build_response1(include_assets=True)
        # Otherwise still no asset: keep chips (soft requirement)
        return _build_response1(include_assets=True)

    # After social context shown, next step is transition to news
    if stage == "SOCIAL_CONTEXT":
        return _build_response3_to_news(last_asset)

    # After transition-to-news, invite chart
    if stage == "TO_NEWS":
        return _build_response4_invite_chart(last_asset)

    # Invite chart stage: if user says yes -> show chart; if no -> remain in news/sentiment flow (no forced transition)
    if stage == "INVITE_CHART":
        if _is_affirm(last_msg):
            # after showing chart, gently encourage profile
            # (we return chart now; next user message will be inferred as ENCOURAGE_PROFILE by assistant text)
            return _build_response4_show_chart(last_asset)
        if _is_decline(last_msg):
            # user stays in News/Sentiment flow; give them a safe short transition again
            return _build_response3_to_news(last_asset)
        # otherwise keep inviting (non-intrusive)
        return _build_response4_invite_chart(last_asset)

    # Encourage profile: yes -> profile stage; no -> keep gentle
    if stage == "ENCOURAGE_PROFILE":
        if _is_affirm(last_msg):
            return _build_response6_profile_stage()
        if _is_decline(last_msg):
            # user refuses: do not force, go back to news flow
            return _build_response3_to_news(last_asset)
        return _build_response5_encourage_profile()

    # Profile QA stage placeholder
    if stage == "PROFILE_QA":
        return {
            "success": True,
            "source": "rule_based_v1",
            "type": "profile_qa_mock",
            "reply": "Got it (mock). I've recorded your answer. Next question (mock) would follow here.",
        }

    # Fallback
    return _build_response1(include_assets=True)
