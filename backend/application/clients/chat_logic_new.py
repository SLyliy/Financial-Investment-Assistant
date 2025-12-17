import random
import re
import json
from functools import lru_cache
from pathlib import Path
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

# 🔥 Response4: 询问用户是否要登录
RESPONSE4_ASK_LOGIN_OPTIONS = [
    "I hope this overview was helpful! To unlock more personalized insights and save your preferences, you can log in to your account.",
    "That's a quick look at the current market sentiment. Would you like to log in to access more features and personalized analysis?",
    "Now you have a clearer picture of the market. Logging in will give you access to more tools and customized content.",
    "This is just a glimpse of what we offer. Log in to explore deeper insights and track your favorite assets.",
]

# 🔥 Response4.1: 用户选择否后，询问是否要使用其他功能
RESPONSE4_1_OTHER_FEATURES_OPTIONS = [
    "No problem! Would you like to explore other features instead? You can check out the Dashboard for a comprehensive market overview.",
    "That's okay! Feel free to explore our Dashboard for real-time market data, or ask me about another asset.",
    "Sure thing! You can still explore our Dashboard to see market trends, or let me know if you'd like to learn about another asset.",
    "Understood! Would you like to visit the Dashboard for more market insights, or ask about a different topic?",
]

# 🔥 其他功能选项
OTHER_FEATURE_CHIPS = [
    {"key": "dashboard", "label": "Go to Dashboard", "icon": "📊", "action": "navigate", "path": "/dashboard"},
    {"key": "calendar", "label": "View Calendar", "icon": "📅", "action": "navigate", "path": "/calendar"},
    {"key": "new_asset", "label": "Ask about another asset", "icon": "🔄", "action": "restart"},
    {"key": "ai_chat", "label": "Try AI Chat", "icon": "🤖", "action": "navigate", "path": "/ai-chat"},
]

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

    # 🔥 3. Response4.1 - 其他功能询问
    other_features_keywords = [
        "explore other features",
        "check out the dashboard",
        "visit the dashboard",
        "ask about another asset",
        "explore our dashboard"
    ]
    if any(keyword in last_a for keyword in other_features_keywords):
        print(f"[DEBUG] Detected stage: OTHER_FEATURES")
        return "OTHER_FEATURES"

    # 🔥 4. Response4 - 登录询问
    login_keywords = [
        "would you like to log in",
        "log in to your account",
        "log in to access more features",
        "logging in will give you access",
        "log in to explore deeper"
    ]
    if any(keyword in last_a for keyword in login_keywords):
        print(f"[DEBUG] Detected stage: ASK_LOGIN")
        return "ASK_LOGIN"

    # 5. Invite chart (old Response4 - 可选保留)
    if "reflected on the chart" in last_a or "would you like to see how this is reflected" in last_a:
        print(f"[DEBUG] Detected stage: INVITE_CHART")
        return "INVITE_CHART"

    # 6. 🔥 Response3 - 新闻过渡
    news_keywords = [
        "review the news driving this sentiment",
        "let's quickly review the news together",
        "move to the news section",
        "shall we complete that framework by reviewing",
        "market sentiment appears to be forming",
        "this score reflects the general market sentiment",
        "browse through the articles",  # 前端 Response3 后添加的跟进消息
        "click continue when you're ready to proceed"  # 前端 Response3 后添加的跟进消息
    ]
    if any(keyword in last_a for keyword in news_keywords):
        print(f"[DEBUG] Detected stage: TO_NEWS")
        return "TO_NEWS"

    # 7. 🔥 Response2 - Social Context（关键修复）
    # 检查多个可能的标识符
    social_keywords = [
        "social environment around",
        "social media score",
        "safeguard uses a score",
        "safeguard social media score",
        "looks like today",
        "continue and see what's happening in the news",  # legacy front-end follow-up prompt
        "would you like to continue",  # current front-end follow-up prompt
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


_POSITIVE_THRESHOLD = 0.15
_NEGATIVE_THRESHOLD = -0.15


_ASSET_LABEL_TO_TICKER = {
    "bitcoin": "BTC",
    "ethereum": "ETH",
    # Use a representative mega-cap for the broad "US Stocks" chip.
    "us stocks": "GOOGL",
    # Best-effort; depends on what exists in the mock feed.
    "indices": "SPY",
    "gold": "XAUUSD",
}


def _asset_to_ticker(asset: str) -> str:
    raw = (asset or "").strip()
    if not raw:
        return ""

    lowered = raw.lower().strip()
    mapped = _ASSET_LABEL_TO_TICKER.get(lowered)
    if mapped:
        return mapped.upper()

    # Handle patterns like "X:00USD" or "CRYPTO:BTC".
    upper = raw.upper().strip()
    if ":" in upper:
        prefix, value = upper.split(":", 1)
        if prefix in {"X", "C", "CRYPTO", "FOREX"} and value:
            return value.strip()

    # Handle patterns like "Bitcoin (BTC)".
    match = re.search(r"\(([A-Z0-9]{2,10})\)", upper)
    if match:
        return match.group(1)

    return upper


def _classify_sentiment(score: float) -> str:
    if score > _POSITIVE_THRESHOLD:
        return "positive"
    if score < _NEGATIVE_THRESHOLD:
        return "negative"
    return "neutral"


def _classify_intensity(article_count: int) -> str:
    if article_count >= 50:
        return "High"
    if article_count >= 20:
        return "Medium"
    return "Low"


def _format_label(label: str) -> str:
    lowered = (label or "").strip().lower()
    if not lowered:
        return "Neutral"
    return lowered.capitalize()


def _trend_icon(trend: str) -> str:
    normalized = (trend or "").strip().lower()
    if normalized == "positive":
        return "up"
    if normalized == "negative":
        return "down"
    return "flat"


@lru_cache(maxsize=3)
def _load_news_sentiment_feed(market: str) -> List[Dict[str, Any]]:
    """
    Load mock AlphaVantage NEWS_SENTIMENT data from backend/_lib.

    Avoid hardcoding filenames by discovering `mock_news_sentiment_*.json` files and
    selecting the one that matches the requested market.
    """
    lib_dir = Path(__file__).resolve().parents[2] / "_lib"
    candidates = list(lib_dir.glob("mock_news_sentiment_*.json"))
    if not candidates:
        return []

    selected: Optional[Path] = None
    normalized_market = (market or "").strip().lower()
    for path in candidates:
        # e.g. news_sentiment_crypto.json -> "crypto"
        stem = path.stem  # mock_news_sentiment_crypto
        if stem.startswith("mock_news_sentiment_"):
            suffix = stem.replace("mock_news_sentiment_", "", 1).lower()
            if suffix == normalized_market:
                selected = path
                break

    # If market doesn't match any discovered file, just pick the first available.
    mock_file = selected or candidates[0]
    try:
        with open(mock_file, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except Exception:
        return []

    items = payload.get("feed") or payload.get("items") or []
    return items if isinstance(items, list) else []


def _compute_sentiment_stats_from_feed(asset: str, feed_items: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    asset_symbol = _asset_to_ticker(asset)
    if not asset_symbol:
        return None

    per_day_scores: Dict[str, List[float]] = {}
    total_articles = 0

    for item in feed_items:
        date_str = item.get("time_published")
        if not isinstance(date_str, str) or not re.match(r"^\d{8}T\d{6}$", date_str):
            continue

        date_key = f"{date_str[0:4]}-{date_str[4:6]}-{date_str[6:8]}"

        ticker_sentiments = item.get("ticker_sentiments") or item.get("ticker_sentiment") or []
        if not isinstance(ticker_sentiments, list):
            continue

        for ts in ticker_sentiments:
            if not isinstance(ts, dict):
                continue

            ticker = (ts.get("ticker") or "").upper()
            if ticker.startswith("CRYPTO:") or ticker.startswith("FOREX:"):
                ticker = ticker.split(":", 1)[1]

            if ticker != asset_symbol:
                continue

            raw_score = ts.get("ticker_sentiment_score")
            if raw_score is None:
                raw_score = ts.get("sentiment_score")
            try:
                score = float(raw_score or 0)
            except Exception:
                score = 0.0

            per_day_scores.setdefault(date_key, []).append(score)
            total_articles += 1

    if not per_day_scores:
        return None

    sorted_days = sorted(per_day_scores.keys())
    daily_averages = [sum(per_day_scores[d]) / len(per_day_scores[d]) for d in sorted_days]

    average = sum(daily_averages) / len(daily_averages)
    latest = daily_averages[-1]
    previous = daily_averages[-2] if len(daily_averages) > 1 else latest

    trend = "neutral"
    if latest > previous + 0.05:
        trend = "positive"
    elif latest < previous - 0.05:
        trend = "negative"

    label = _classify_sentiment(latest)

    return {
        "symbol": asset_symbol,
        "latest": round(latest, 3),
        "average": round(average, 3),
        "articles": total_articles,
        "label": label,
        "trend": trend,
    }


def _extract_recent_news(asset: str, limit: int = 3) -> List[Dict[str, Any]]:
    """
    Return up to `limit` most recent news items for the given asset from mock NEWS_SENTIMENT feeds.
    """
    asset_symbol = _asset_to_ticker(asset)
    if not asset_symbol or limit <= 0:
        return []

    best_items: List[Dict[str, Any]] = []

    for market in ("crypto", "forex", "stocks"):
        feed_items = _load_news_sentiment_feed(market)
        matched: List[Dict[str, Any]] = []

        for item in feed_items:
            ticker_sentiments = item.get("ticker_sentiments") or item.get("ticker_sentiment") or []
            if not isinstance(ticker_sentiments, list):
                continue

            found = False
            for ts in ticker_sentiments:
                if not isinstance(ts, dict):
                    continue
                ticker = (ts.get("ticker") or "").upper()
                if ticker.startswith("CRYPTO:") or ticker.startswith("FOREX:"):
                    ticker = ticker.split(":", 1)[1]
                if ticker == asset_symbol:
                    found = True
                    break

            if not found:
                continue

            time_published = item.get("time_published") or ""
            matched.append(
                {
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "source": item.get("source"),
                    "time_published": time_published,
                }
            )

        matched.sort(key=lambda x: x.get("time_published") or "", reverse=True)
        matched = matched[:limit]

        if len(matched) > len(best_items):
            best_items = matched

    return best_items[:limit]


def _social_card(asset: str) -> Dict[str, Any]:
    best_stats: Optional[Dict[str, Any]] = None
    best_articles = -1

    for market in ("crypto", "forex", "stocks"):
        feed_items = _load_news_sentiment_feed(market)
        stats = _compute_sentiment_stats_from_feed(asset, feed_items)
        if not stats:
            continue
        if stats["articles"] > best_articles:
            best_stats = stats
            best_articles = stats["articles"]

    if not best_stats:
        return {
            "asset": asset,
            "symbol": _asset_to_ticker(asset) or asset,
            "latest": 0.0,
            "average": 0.0,
            "articles": 0,
            "label": "neutral",
            "trend": "neutral",
            "latest_text": "0.000 (Neutral)",
            "average_text": "0.000",
            "articles_text": "0",
            "trend_icon": "flat",
            "score": 0.0,
            "tone": "neutral",
            "intensity": "Low",
        }

    label_display = _format_label(best_stats["label"])
    latest_value = float(best_stats["latest"])
    average_value = float(best_stats["average"])
    articles_value = int(best_stats["articles"])

    intensity = _classify_intensity(int(best_stats["articles"]))
    return {
        **best_stats,
        "asset": asset,
        # --- fields to match the UI card (Latest / Average / Articles) ---
        "latest_text": f"{latest_value:.3f} ({label_display})",
        "average_text": f"{average_value:.3f}",
        "articles_text": str(articles_value),
        "trend_icon": _trend_icon(best_stats["trend"]),
        "score": best_stats["latest"],
        "tone": best_stats["label"],
        "intensity": intensity,
    }


def _build_response2(asset: str) -> Dict[str, Any]:
    opener = f"Great - let's take a look at what the social environment around {asset} looks like today."
    return {
        "success": True,
        "source": "rule_based_v1",
        "type": "response2_asset_overview",
        "asset": asset,
        "reply": opener,
        "social_explanation": random.choice(SOCIAL_EXPLANATION_TEMPLATES),
        "social_card": _social_card(asset),
    }


# 🔥 Response3: 从社交环境过渡到新闻展示（您负责的核心功能）
def _build_response3_to_news(asset: Optional[str]) -> Dict[str, Any]:
    """
    构建 Response3：从 Social Context 过渡到新闻展示
    
    前端会根据 type="response3_transition_to_news" 展示新闻（对话气泡）
    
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
        payload["news"] = _extract_recent_news(asset, limit=3)
        payload["news_limit"] = 3
    
    return payload


# 🔥 Response4: 询问用户是否要登录
def _build_response4_ask_login(asset: Optional[str]) -> Dict[str, Any]:
    """
    构建 Response4：新闻展示后询问用户是否要登录
    
    前端会根据 type="response4_ask_login" 显示登录询问和 Yes/No 按钮
    
    Args:
        asset: 当前讨论的资产名称
        
    Returns:
        包含登录询问和操作按钮的响应
    """
    msg = random.choice(RESPONSE4_ASK_LOGIN_OPTIONS)
    
    payload: Dict[str, Any] = {
        "success": True,
        "source": "rule_based_v1",
        "type": "response4_ask_login",
        "reply": msg,
        "cta": "Would you like to log in?",
        "actions": [
            {"key": "login", "label": "Yes, Log In", "icon": "✓", "action": "navigate", "path": "/login"},
            {"key": "skip_login", "label": "No, Thanks", "icon": "✗", "action": "continue"},
        ],
    }
    
    if asset:
        payload["asset"] = asset
    
    return payload


# 🔥 Response4.1: 用户选择不登录后，询问是否要使用其他功能
def _build_response4_1_other_features(asset: Optional[str]) -> Dict[str, Any]:
    """
    构建 Response4.1：用户选择不登录后，提供其他功能选项
    
    前端会根据 type="response4_1_other_features" 显示其他功能选项
    
    Args:
        asset: 当前讨论的资产名称
        
    Returns:
        包含其他功能选项的响应
    """
    msg = random.choice(RESPONSE4_1_OTHER_FEATURES_OPTIONS)
    
    payload: Dict[str, Any] = {
        "success": True,
        "source": "rule_based_v1",
        "type": "response4_1_other_features",
        "reply": msg,
        "features": OTHER_FEATURE_CHIPS,
    }
    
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

    # 🔥 关键修复：在特定阶段优先处理 yes/no 回复，避免被误识别为资产
    # ASK_LOGIN 阶段的 yes/no 处理
    if stage == "ASK_LOGIN":
        if _is_affirm(last_msg):
            return {
                "success": True,
                "source": "rule_based_v1",
                "type": "response4_navigate_login",
                "reply": "Great! Redirecting you to the login page...",
                "action": "navigate",
                "path": "/login"
            }
        if _is_decline(last_msg):
            print(f"[DEBUG] User declined login, showing other features for asset: {last_asset}")
            return _build_response4_1_other_features(last_asset)
        # 如果不是 yes/no，检查是否是资产（继续下面的逻辑）

    # 🔥 用户提供了新资产，直接跳转到 Response2
    # 但要排除简单的肯定/否定回复被误识别的情况
    if asset and not _is_affirm(last_msg) and not _is_decline(last_msg):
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
            "reply": "Would you like to continue?",
            "cta": True
        }

    # 🔥 Response3 之后 → Response4 (询问登录)
    if stage == "TO_NEWS":
        # 用户点击 Continue 或确认后，进入 Response4 询问登录
        if _normalize(last_msg) in ["continue", "next", "go", "yes", "proceed", "let's go", "okay", "ok"]:
            print(f"[DEBUG] After Response3, moving to Response4 (ask login) for asset: {last_asset}")
            return _build_response4_ask_login(last_asset)
        
        # 等待用户确认
        return {
            "success": True,
            "source": "rule_based_v1",
            "type": "waiting_user_confirmation",
            "reply": "Take your time reviewing the news. When you're ready, let me know!",
            "cta": True
        }

    # 🔥 ASK_LOGIN 阶段已在上面优先处理，这里只需要重复询问
    if stage == "ASK_LOGIN":
        # 其他输入（不是 yes/no），重复询问
        return _build_response4_ask_login(last_asset)

    # 🔥 Response4.1 - 其他功能选择
    if stage == "OTHER_FEATURES":
        lowered = _normalize(last_msg)
        
        # 用户选择去 Dashboard
        if "dashboard" in lowered:
            return {
                "success": True,
                "source": "rule_based_v1",
                "type": "response4_1_navigate_dashboard",
                "reply": "Sure! Taking you to the Dashboard for a comprehensive market overview.",
                "action": "navigate",
                "path": "/dashboard"
            }
        
        # 用户选择询问其他资产
        if "another asset" in lowered or "new asset" in lowered or "different" in lowered:
            return {
                "success": True,
                "source": "rule_based_v1",
                "type": "response4_1_restart",
                "reply": "Of course! What asset would you like to explore? Try: Gold, Bitcoin, Ethereum, US Stocks, or Indices.",
                "assets": ASSET_CHIPS
            }
        
        # 用户选择 AI Chat
        if "ai chat" in lowered or "chat" in lowered:
            return {
                "success": True,
                "source": "rule_based_v1",
                "type": "response4_1_navigate_ai_chat",
                "reply": "Great choice! Redirecting you to our AI Chat for more in-depth conversations.",
                "action": "navigate",
                "path": "/ai-chat"
            }
        
        # 其他输入，重复显示选项
        return _build_response4_1_other_features(last_asset)

    # Response4 - Invite chart (保留旧逻辑，可选)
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
