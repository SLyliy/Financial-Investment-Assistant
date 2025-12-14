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
    "I understand your question. Before I can interpret it in a healthier way for you, let's first take a look at the overall market environment.\nIf you're ready, we can go through it step by step.",
    "I see what you're asking. To frame this properly, it will help to quickly review some key market signals first.\nShall we begin?",
    "This is an important question. Before I answer, let's briefly look at what's currently happening in the market so that the interpretation makes more sense.\nAre you ready?",
    "I've picked up your question. To give you a clearer perspective, I'd first like to take a quick look at the overall market environment.\nShall we go through it together?",
]

RESPONSE1_1_PROMPT = (
    "You've asked a broad market-related question, which is totally fine.\n"
    "To give you a clearer perspective, could you first choose which area you're most interested in?"
)

SOCIAL_EXPLANATION_TEMPLATES = [
    "Safeguard uses a score that evaluates these discussions based on both intensity and emotional tone.",
    "At this stage, Safeguard proceeds using a dedicated score that summarizes social media discussions within a single framework.",
    "The Safeguard Social Media Score considers not only the volume of conversations, but also their tone.",
    "This assessment is based on the score Safeguard uses to make sense of social discussions.",
    "Here, Safeguard relies on a score designed to help interpret social media activity more clearly.",
]

# 🔥 Response3 新闻过渡选项（您负责的部分）
RESPONSE3_NEWS_TRANSITION_OPTIONS = [
    # Option 1 (Most regulator-friendly)
    "This score reflects the general market sentiment. Let's now review the news that is shaping this sentiment together.",
    
    # Option 2 (Soft, conversational tone)
    "The sentiment we see here may not be sufficient on its own. Let's quickly review the news together to complete the context.",
    
    # Option 3 (Awareness-focused)
    "Market sentiment appears to be forming in this direction. To understand what's behind it, we can move to the news section.",
    
    # Option 4 (User control + safe language)
    "This chart provides a framework. Shall we complete that framework by reviewing the related news together?",
    
    # Option 5 (Shortest & safest)
    "Let's now review the news driving this sentiment together.",
]

RESPONSE4_INVITE_CHART_MESSAGE = (
    "These kinds of social dynamics can sometimes indicate periods where price behavior may be influenced "
    "by perception rather than fundamentals."
)
RESPONSE4_INVITE_CHART_CTA = "Would you like to see how this is reflected on the chart?"

RESPONSE5_ENCOURAGE_PROFILE_OPTIONS = [
    "Same information can be interpreted differently by different people.\n"
    "To present the content more clearly, we'd like to briefly understand your perspective.",
    "To place the content in better context, we can gather a bit of information about your approach.",
    "This application aims to present information through different perspectives rather than a single view.\n"
    "You can create a short profile to enable this.",
    "Understanding your preferences and approach briefly can help us present the content more appropriately.",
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
    lowered = _normalize(text)
    greetings = ["hello", "hi", "hey", "what can you do", "help", "???"]

    if lowered in greetings:
        return True

    if len(lowered.split()) <= 2:
        return True

    return False


def _extract_asset(text: str) -> Optional[str]:
    lowered = _normalize(text)
    for chip in ASSET_CHIPS:
        key = re.escape(chip["key"])
        label = re.escape(chip["label"].lower())
        if re.search(rf"\b{key}\b", lowered) or re.search(rf"\b{label}\b", lowered):
            return chip["label"]

    def similar(a: str, b: str) -> bool:
        if abs(len(a) - len(b)) > 2:
            return False
        diff = sum(x != y for x, y in zip(a, b))
        return diff <= 2

    for chip in ASSET_CHIPS:
        if similar(lowered, chip["key"]) or similar(lowered, chip["label"].lower()):
            return chip["label"]
    return None


def _infer_stage_from_history(messages: List[Dict[str, str]]) -> str:
    """
    🔥 改进版：基于消息历史推断当前阶段
    
    关键修复：
    1. 检查最后的 assistant 消息类型（如果存在）
    2. 按优先级从高到低匹配关键词
    3. 添加更多诊断日志
    """
    assistant_msgs = [m for m in messages if m.get("role") == "assistant"]
    
    # 🔥 新增：打印最后 3 条消息用于调试
    print(f"[DEBUG] Last 3 messages:")
    for m in messages[-3:]:
        role = m.get("role", "unknown")
        content = (m.get("content", "") or "")[:100]
        print(f"  {role}: {content}")
    
    if not assistant_msgs:
        print(f"[DEBUG] No assistant messages, returning HOME_INIT")
        return "HOME_INIT"

    last_assistant_msg = assistant_msgs[-1]
    last_a = _normalize(last_assistant_msg.get("content", "") or "")
    
    print(f"[DEBUG] Last assistant message (normalized): {last_a[:100]}")

    # 🔥 按优先级检查（从最具体到最模糊）

    # 1. Profile QA stage
    if "answers a set of questions designed to build their profile" in last_a:
        print(f"[DEBUG] Detected stage: PROFILE_QA")
        return "PROFILE_QA"

    # 2. Encourage profile
    if "create a short profile" in last_a or "understanding your preferences" in last_a:
        print(f"[DEBUG] Detected stage: ENCOURAGE_PROFILE")
        return "ENCOURAGE_PROFILE"

    # 3. Invite chart (Response4)
    if "reflected on the chart" in last_a or "would you like to see how this is reflected" in last_a:
        print(f"[DEBUG] Detected stage: INVITE_CHART")
        return "INVITE_CHART"

    # 4. 🔥 Response3 - 新闻过渡
    news_keywords = [
        "review the news driving this sentiment",
        "let's quickly review the news together",
        "move to the news section",
        "shall we complete that framework by reviewing",
        "market sentiment appears to be forming",
        "this score reflects the general market sentiment"
    ]
    if any(keyword in last_a for keyword in news_keywords):
        print(f"[DEBUG] Detected stage: TO_NEWS")
        return "TO_NEWS"

    # 5. 🔥 Response2 - Social Context（关键修复）
    # 检查多个可能的标识符
    social_keywords = [
        "social environment around",
        "social media score",
        "safeguard uses a score",
        "safeguard social media score",
        "looks like today"
    ]
    
    # 🔥 新增：检查倒数第二条消息是否是 Response2
    if len(assistant_msgs) >= 2:
        second_last = _normalize(assistant_msgs[-2].get("content", "") or "")
        if any(kw in second_last for kw in social_keywords):
            # 如果倒数第二条是 Response2，检查最后一条是否是 "Continue" 提示
            if "ready to see the news" in last_a or "shall we take one more step" in last_a:
                print(f"[DEBUG] Detected stage: SOCIAL_CONTEXT (from continuation prompt)")
                return "SOCIAL_CONTEXT"
    
    # 检查最后一条消息
    if any(kw in last_a for kw in social_keywords):
        print(f"[DEBUG] Detected stage: SOCIAL_CONTEXT")
        return "SOCIAL_CONTEXT"

    # 6. Response1.1 - Need tag
    if "choose which area you're most interested in" in last_a:
        print(f"[DEBUG] Detected stage: NEED_TAG")
        return "NEED_TAG"

    print(f"[DEBUG] No stage matched, returning HOME_INIT")
    return "HOME_INIT"


def _infer_last_asset_from_history(messages: List[Dict[str, str]]) -> Optional[str]:
    """
    从消息历史中提取最近提到的资产
    """
    # 1) 从用户消息中查找
    for m in reversed(messages):
        content = m.get("content", "") or ""
        asset = _extract_asset(content)
        if asset:
            print(f"[DEBUG] Found asset from user message: {asset}")
            return asset

    # 2) 从 assistant 的 Response2 中提取
    assistant_msgs = [m for m in messages if m.get("role") == "assistant"]
    for m in reversed(assistant_msgs):
        txt = m.get("content", "") or ""
        match = re.search(r"around\s+([A-Za-z ]+)\s+looks like today", txt, re.IGNORECASE)
        if match:
            guess = match.group(1).strip()
            normalized = _extract_asset(guess)
            asset = normalized or guess
            print(f"[DEBUG] Found asset from assistant message: {asset}")
            return asset

    print(f"[DEBUG] No asset found in history")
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
    return {"asset": asset, "score": 68, "tone": "Positive", "intensity": "High"}


def _mock_news(asset: str) -> List[str]:
    return [
        f"{asset} sees strong institutional inflows today",
        "ETF activity pushes sentiment higher",
        "Market uncertainty drives volatility across the sector",
    ]


def _build_response2(asset: str) -> Dict[str, Any]:
    opener = f"Great - let's take a look at what the social environment around {asset} looks like today."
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


# 🔥 Response3: 从社交环境过渡到新闻展示（您负责的核心功能）
def _build_response3_to_news(asset: Optional[str]) -> Dict[str, Any]:
    """
    构建 Response3：从 Social Context 过渡到新闻展示
    
    前端会根据 type="response3_transition_to_news" 触发 NewsSection 组件显示
    
    Args:
        asset: 当前讨论的资产名称（例如 "Bitcoin", "Gold"）
        
    Returns:
        {
            "success": True,
            "type": "response3_transition_to_news",
            "reply": "Let's now review the news...",
            "asset": "Bitcoin"
        }
    """
    # 🔥 随机选择一个过渡文本（5个选项）
    msg = random.choice(RESPONSE3_NEWS_TRANSITION_OPTIONS)
    
    payload: Dict[str, Any] = {
        "success": True,
        "source": "rule_based_v1",
        "type": "response3_transition_to_news",  # 🔥 前端识别标志
        "reply": msg,
    }
    
    # 传递资产信息给前端
    if asset:
        payload["asset"] = asset
    
    return payload


def _build_response4_invite_chart(asset: Optional[str]) -> Dict[str, Any]:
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
    State machine routing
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

    print(f"[DEBUG] Stage: {stage}, Last message: '{last_msg}', Asset: {asset}, Last asset: {last_asset}")

    # 第一次用户输入
    if is_first_user_turn:
        if _ambiguous_or_unstructured_(last_msg):
            return _build_response1(unclear=True)
        return _build_response1(unclear=False)

    # 🔥 用户提供了新资产，直接跳转到 Response2
    if asset:
        return _build_response2(asset)

    # 初始阶段
    if stage in ["HOME_INIT", "NEED_TAG"]:
        if _ambiguous_or_unstructured_(last_msg) or len(_normalize(last_msg).split()) <= 3:
            return _build_response1(unclear=True)
        return _build_response1(unclear=True)

    # 🔥 Response2 之后 → Response3
    if stage == "SOCIAL_CONTEXT":
        # 检查是否是继续命令
        if _normalize(last_msg) in ["continue", "next", "go", "yes", "show news", "proceed", "let's go", "okay", "ok"]:
            print(f"[DEBUG] Transitioning to Response3 for asset: {last_asset}")
            return _build_response3_to_news(last_asset)
        
        # 等待用户确认
        return {
            "success": True,
            "source": "rule_based_v1",
            "type": "waiting_user_confirmation",
            "reply": "Ready to see the news driving this sentiment?",
            "cta": True
        }

    # 🔥 Response3 之后 → Response4
    if stage == "TO_NEWS":
        print(f"[DEBUG] After Response3, moving to Response4 for asset: {last_asset}")
        return _build_response4_invite_chart(last_asset)

    # Response4 - Invite chart
    if stage == "INVITE_CHART":
        if _is_affirm(last_msg):
            return _build_response4_show_chart(last_asset)
        if _is_decline(last_msg):
            return _build_response5_encourage_profile()
        return _build_response4_invite_chart(last_asset)

    # Response5 - Encourage profile
    if stage == "ENCOURAGE_PROFILE":
        if _is_affirm(last_msg):
            return _build_response6_profile_stage()
        if _is_decline(last_msg):
            return {
                "success": True,
                "type": "conversation_end",
                "reply": "No problem! Feel free to explore more or ask another question."
            }
        return _build_response5_encourage_profile()

    # Response6 - Profile QA
    if stage == "PROFILE_QA":
        return {
            "success": True,
            "type": "profile_qa_mock",
            "reply": "Got it! I've recorded your answer. (Next question would follow here)"
        }

    # Fallback
    return _build_response1(unclear=True)