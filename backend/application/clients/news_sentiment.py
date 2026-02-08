import os
import aiohttp
from typing import Dict, Any, List, Optional
from datetime import datetime


class NewsSentimentClient:
    def __init__(self):
        self.alphavantage_key = os.getenv("ALPHAVANTAGE_API_KEY")
        self.alphavantage_url = "https://www.alphavantage.co/query"
        if not self.alphavantage_key:
            # Allow service to start even if key is missing.
            # Endpoints will return a clear error instead of crashing the app.
            self.alphavantage_key = None
    
    async def get_news_sentiment(
        self,
        tickers: Optional[str] = None,
        topics: Optional[str] = None,
        time_from: Optional[str] = None,
        time_to: Optional[str] = None,
        sort: str = "LATEST",
        limit: int = 50
    ) -> Dict[str, Any]:
        try:
            if not self.alphavantage_key:
                return {
                    "success": False,
                    "error": "ALPHAVANTAGE_API_KEY not set",
                    "items": []
                }
            params = {
                "function": "NEWS_SENTIMENT",
                "apikey": self.alphavantage_key,
                "sort": sort,
                "limit": min(limit, 1000)  # API limit is 1000
            }
            
            if tickers:
                params["tickers"] = tickers
            
            if topics:
                params["topics"] = topics
            
            if time_from:
                params["time_from"] = time_from
            
            if time_to:
                params["time_to"] = time_to
            
            async with aiohttp.ClientSession() as session:
                async with session.get(self.alphavantage_url, params=params) as response:
                    data = await response.json()
                    
                    if "feed" in data:
                        news_items = []
                        
                        for article in data["feed"]:
                            # Parse ticker-specific sentiments
                            ticker_sentiments = []
                            if "ticker_sentiment" in article:
                                for ts in article["ticker_sentiment"]:
                                    ticker_sentiments.append({
                                        "ticker": ts.get("ticker"),
                                        "relevance_score": float(ts.get("relevance_score", 0)),
                                        "sentiment_score": float(ts.get("ticker_sentiment_score", 0)),
                                        "sentiment_label": ts.get("ticker_sentiment_label", "Neutral")
                                    })
                            
                            # Parse topics
                            topics_list = []
                            if "topics" in article:
                                for topic in article["topics"]:
                                    topics_list.append({
                                        "topic": topic.get("topic"),
                                        "relevance_score": float(topic.get("relevance_score", 0))
                                    })
                            
                            news_items.append({
                                "title": article.get("title"),
                                "url": article.get("url"),
                                "time_published": article.get("time_published"),
                                "authors": article.get("authors", []),
                                "summary": article.get("summary"),
                                "banner_image": article.get("banner_image"),
                                "source": article.get("source"),
                                "category": article.get("category_within_source"),
                                "source_domain": article.get("source_domain"),
                                "overall_sentiment_score": float(article.get("overall_sentiment_score", 0)),
                                "overall_sentiment_label": article.get("overall_sentiment_label", "Neutral"),
                                "ticker_sentiments": ticker_sentiments,
                                "topics": topics_list
                            })
                        
                        return {
                            "success": True,
                            "provider": "AlphaVantage",
                            "items": news_items,
                            "count": len(news_items),
                            "sentiment_score_definition": data.get("sentiment_score_definition")
                        }
                    else:
                        error_msg = data.get("Note") or data.get("Error Message", "Unknown error")
                        return {
                            "success": False,
                            "error": error_msg,
                            "items": []
                        }
                    
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "items": []
            }
    
    async def get_top_gainers_losers(self) -> Dict[str, Any]:
        try:
            params = {
                "function": "TOP_GAINERS_LOSERS",
                "apikey": self.alphavantage_key
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(self.alphavantage_url, params=params) as response:
                    data = await response.json()
                    
                    if "top_gainers" in data:
                        return {
                            "success": True,
                            "provider": "AlphaVantage",
                            "metadata": {
                                "last_updated": data.get("last_updated")
                            },
                            "top_gainers": data.get("top_gainers", []),
                            "top_losers": data.get("top_losers", []),
                            "most_actively_traded": data.get("most_actively_traded", [])
                        }
                    else:
                        error_msg = data.get("Note") or data.get("Error Message", "Unknown error")
                        return {
                            "success": False,
                            "error": error_msg
                        }
                    
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    async def analyze_sentiment_summary(
        self,
        tickers: str,
        time_from: Optional[str] = None,
        time_to: Optional[str] = None
    ) -> Dict[str, Any]:
        try:
            # First get the news sentiment data
            news_data = await self.get_news_sentiment(
                tickers=tickers,
                time_from=time_from,
                time_to=time_to,
                limit=1000
            )
            
            if not news_data.get("success"):
                return news_data
            
            # Aggregate sentiment scores by ticker
            ticker_list = [t.strip() for t in tickers.split(",")]
            sentiment_summary = {}
            
            for ticker in ticker_list:
                scores = []
                article_count = 0
                
                for article in news_data["items"]:
                    for ts in article.get("ticker_sentiments", []):
                        if ts["ticker"] == ticker:
                            scores.append(ts["sentiment_score"])
                            article_count += 1
                
                if scores:
                    avg_sentiment = sum(scores) / len(scores)
                    sentiment_summary[ticker] = {
                        "average_sentiment_score": avg_sentiment,
                        "sentiment_label": self._classify_sentiment(avg_sentiment),
                        "article_count": article_count,
                        "positive_mentions": sum(1 for s in scores if s > 0.15),
                        "negative_mentions": sum(1 for s in scores if s < -0.15),
                        "neutral_mentions": sum(1 for s in scores if -0.15 <= s <= 0.15)
                    }
            
            return {
                "success": True,
                "provider": "AlphaVantage",
                "tickers": ticker_list,
                "sentiment_summary": sentiment_summary,
                "total_articles": news_data["count"]
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    async def analyze_general_sentiment(
        self,
        tickers: Optional[str] = None,
        topics: Optional[str] = None,
        time_from: Optional[str] = None,
        time_to: Optional[str] = None,
        sort: str = "LATEST",
        limit: int = 1000
    ) -> Dict[str, Any]:
        try:
            news_data = await self.get_news_sentiment(
                tickers=tickers,
                topics=topics,
                time_from=time_from,
                time_to=time_to,
                sort=sort,
                limit=min(limit, 1000)
            )

            if not news_data.get("success"):
                return news_data

            summary = self.summarize_general_items(news_data.get("items", []))
            summary.update({
                "success": True,
                "provider": news_data.get("provider"),
                "sentiment_score_definition": news_data.get("sentiment_score_definition")
            })
            return summary

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    @staticmethod
    def _classify_sentiment(score: float) -> str:
        if score > 0.15:
            return "Bullish"
        elif score < -0.15:
            return "Bearish"
        else:
            return "Neutral"

    @staticmethod
    def _normalize_sentiment_label(label: Optional[str]) -> str:
        if not label:
            return "Neutral"
        cleaned = label.strip().replace("_", " ").replace("-", " ").lower()
        if "bullish" in cleaned and "somewhat" in cleaned:
            return "Somewhat Bullish"
        if "bearish" in cleaned and "somewhat" in cleaned:
            return "Somewhat Bearish"
        if "bullish" in cleaned:
            return "Bullish"
        if "bearish" in cleaned:
            return "Bearish"
        return "Neutral"

    @classmethod
    def summarize_general_items(cls, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        counts = {
            "Bullish": 0,
            "Somewhat Bullish": 0,
            "Neutral": 0,
            "Somewhat Bearish": 0,
            "Bearish": 0
        }
        scores = []

        for item in items:
            score = item.get("overall_sentiment_score")
            if score is not None:
                try:
                    scores.append(float(score))
                except (TypeError, ValueError):
                    pass

            label = cls._normalize_sentiment_label(item.get("overall_sentiment_label"))
            counts[label] = counts.get(label, 0) + 1

        total_articles = len(items)
        scored_articles = len(scores)
        average_score = sum(scores) / scored_articles if scored_articles else 0.0

        dominant_sentiment = "Neutral"
        if counts:
            max_count = max(counts.values())
            if max_count > 0:
                top_labels = [label for label, count in counts.items() if count == max_count]
                dominant_sentiment = "Neutral" if "Neutral" in top_labels else sorted(top_labels)[0]

        return {
            "total_articles": total_articles,
            "scored_articles": scored_articles,
            "average_sentiment_score": round(average_score, 4),
            "dominant_sentiment": dominant_sentiment,
            "sentiment_breakdown": counts
        }
