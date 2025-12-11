import os
import aiohttp
from typing import Dict, Any, List, Optional
from datetime import datetime


class NewsSentimentClient:
    def __init__(self):
        self.alphavantage_key = os.getenv("ALPHAVANTAGE_API_KEY")
        self.alphavantage_url = "https://www.alphavantage.co/query"
        
        if not self.alphavantage_key:
            raise ValueError("ALPHAVANTAGE_API_KEY environment variable not set")
    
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
    
    @staticmethod
    def _classify_sentiment(score: float) -> str:
        if score > 0.15:
            return "Bullish"
        elif score < -0.15:
            return "Bearish"
        else:
            return "Neutral"
