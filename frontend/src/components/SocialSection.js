import React, { useEffect, useState } from 'react';
import { apiService } from '../services/api';
import { MessageSquare, ExternalLink, ChevronDown, ChevronUp } from 'lucide-react';

export default function SocialSection({ coin, preferredCoins = [], selectedAsset = null }) {
  const [socialPosts, setSocialPosts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [expandedPosts, setExpandedPosts] = useState({});

  useEffect(() => {
    let isMounted = true;
    setLoading(true);

    // Determine subreddit based on selectedAsset or coin
    const fetchRedditPosts = async () => {
      try {
        let subreddit = 'CryptoCurrency'; // Default subreddit
        
        // Priority 1: Use selectedAsset ticker if available
        if (selectedAsset?.ticker) {
          const ticker = selectedAsset.ticker.toLowerCase();
          const category = selectedAsset.category?.toLowerCase();
          
          // Different subreddit maps based on category
          if (category === 'crypto') {
            const cryptoSubredditMap = {
              'btc': 'Bitcoin',
              'eth': 'ethereum',
              'sol': 'solana',
              'ada': 'cardano',
              'doge': 'dogecoin',
              'xrp': 'Ripple',
              'matic': 'maticnetwork',
              'dot': 'dot',
              'link': 'Chainlink',
              'avax': 'Avax',
              'usdt': 'Tether',
              'bnb': 'binance',
              'usdc': 'Coinbase',
            };
            subreddit = cryptoSubredditMap[ticker] || 'CryptoCurrency';
          } else if (category === 'stock') {
            // For stocks, use stock-related subreddits or ticker-specific ones
            const stockSubredditMap = {
              'aapl': 'AAPL',
              'googl': 'google',
              'msft': 'microsoft',
              'tsla': 'teslainvestorsclub',
              'amzn': 'amazon',
              'nvda': 'NVDA_Stock',
              'meta': 'facebook',
            };
            subreddit = stockSubredditMap[ticker] || 'stocks';
          } else if (category === 'forex') {
            subreddit = 'Forex';
          } else if (category === 'futures') {
            subreddit = 'FuturesTrading';
          }
        } 
        // Priority 2: Use coin symbol if no selectedAsset
        else if (coin?.symbol) {
          const symbol = coin.symbol.toLowerCase();
          const subredditMap = {
            'btc': 'Bitcoin',
            'eth': 'ethereum',
            'sol': 'solana',
            'ada': 'cardano',
            'doge': 'dogecoin',
            'xrp': 'Ripple',
            'matic': 'maticnetwork',
            'dot': 'dot',
            'link': 'Chainlink',
            'avax': 'Avax',
          };
          subreddit = subredditMap[symbol] || 'CryptoCurrency';
        }

        console.log(`Fetching Reddit posts from r/${subreddit} for`, selectedAsset || coin);
        const response = await apiService.getSocialRedditData(subreddit, 'hot', 25, 'day');

        if (response.success && Array.isArray(response.posts)) {
          const posts = response.posts.map(post => ({
            id: post.id || '',
            title: post.title || '',
            content: post.content || '',
            time: post.created_utc ? new Date(post.created_utc * 1000).toISOString() : '',
            source: `r/${post.subreddit}` || 'Reddit',
            url: post.url || '',
            permalink: post.permalink || '',
            author: post.author || '',
            score: post.score || 0,
            num_comments: post.num_comments || 0,
            upvote_ratio: post.upvote_ratio || 0,
            comments: [], // Comments can be fetched separately if needed
          }));

          // Filter to only one post per unique title
          const seenTitles = new Set();
          const uniquePosts = posts.filter(post => {
            if (post.title && !seenTitles.has(post.title)) {
              seenTitles.add(post.title);
              return true;
            }
            return false;
          });

          if (isMounted) {
            setSocialPosts(uniquePosts);
            setLoading(false);
          }
        } else {
          throw new Error('Invalid response format');
        }
      } catch (err) {
        console.error('Error fetching Reddit posts:', err);
        if (isMounted) {
          setError('Failed to load Reddit posts.');
          setLoading(false);
        }
      }
    };

    fetchRedditPosts();
    return () => { isMounted = false; };
  }, [coin, preferredCoins, selectedAsset]);

  // Helper: check if a post is related to a coin/asset symbol (strict whole word match)
  const isRelatedToCoin = (post, coinObj) => {
    // If we have selectedAsset, use it
    if (selectedAsset) {
      const termsToMatch = [];
      if (selectedAsset.ticker) termsToMatch.push(selectedAsset.ticker.toUpperCase());
      if (selectedAsset.name) termsToMatch.push(selectedAsset.name.toLowerCase());
      if (termsToMatch.length === 0) return false;

      const regex = new RegExp(`(^|[^a-zA-Z0-9])(${termsToMatch.join('|')})([^a-zA-Z0-9]|$)`, 'i');
      return regex.test(post.title) || regex.test(post.content);
    }

    // Otherwise use coinObj
    if (!coinObj) return false;

    const termsToMatch = [];
    if (coinObj.symbol) termsToMatch.push(coinObj.symbol.toUpperCase());
    if (coinObj.name) termsToMatch.push(coinObj.name.toLowerCase());
    if (termsToMatch.length === 0) return false;

    const regex = new RegExp(`(^|[^a-zA-Z0-9])(${termsToMatch.join('|')})([^a-zA-Z0-9]|$)`, 'i');
    return regex.test(post.title) || regex.test(post.content);
  };

  // Helper: check if a post is related to any of the preferred coins
  const isRelatedToAnyPreferred = (post) => {
    return preferredCoins.some(symbol => isRelatedToCoin(post, { symbol }));
  };

  // Filtering logic
  let relatedPosts = [];
  let generalPosts = [];
  
  if (coin?.symbol) {
    relatedPosts = socialPosts.filter(post => isRelatedToCoin(post, coin));
    generalPosts = socialPosts.filter(post => !isRelatedToCoin(post, coin));
  } else if (preferredCoins.length > 0) {
    relatedPosts = socialPosts.filter(isRelatedToAnyPreferred);
    generalPosts = socialPosts.filter(post => !isRelatedToAnyPreferred(post));
  } else {
    generalPosts = socialPosts;
  }
  
  // Sort by time descending (latest first)
  const sortByTimeDesc = arr => arr.slice().sort((a, b) => new Date(b.time) - new Date(a.time));
  relatedPosts = sortByTimeDesc(relatedPosts);
  generalPosts = sortByTimeDesc(generalPosts);

  // Limit display to maximum 10 items total
  const displayRelatedPosts = relatedPosts.length > 0 && generalPosts.length > 0
    ? relatedPosts.slice(0, 5)
    : relatedPosts.slice(0, 10);
  
  const displayGeneralPosts = relatedPosts.length > 0 && generalPosts.length > 0
    ? generalPosts.slice(0, 5)
    : generalPosts.slice(0, 10);

  // Helper to toggle expanded state
  const toggleExpand = (idx) => {
    setExpandedPosts(prev => ({ ...prev, [idx]: !prev[idx] }));
  };

  // Helper to format time as 'Posted x minutes/hours/days/months/years ago'
  const getRelativeTime = (isoString) => {
    if (!isoString) return '';
    const now = new Date();
    const postDate = new Date(isoString);
    const diffMs = now - postDate;
    const diffSec = Math.floor(diffMs / 1000);
    
    if (diffSec < 60) return 'just now';
    const diffMin = Math.floor(diffSec / 60);
    if (diffMin < 60) return `${diffMin}m ago`;
    const diffHr = Math.floor(diffMin / 60);
    if (diffHr < 24) return `${diffHr}h ago`;
    const diffDay = Math.floor(diffHr / 24);
    if (diffDay < 30) return `${diffDay}d ago`;
    const diffMonth = Math.floor(diffDay / 30);
    if (diffMonth < 12) return `${diffMonth}mo ago`;
    const diffYear = Math.floor(diffMonth / 12);
    return `${diffYear}y ago`;
  };

  // Helper to get the first N words of a string
  const getFirstWords = (text, wordCount = 20) => {
    if (!text) return '';
    const words = text.split(' ');
    if (words.length <= wordCount) return text;
    return words.slice(0, wordCount).join(' ') + '...';
  };

  // Helper to get coin/asset label for section header
  const getCoinLabel = () => {
    // Priority 1: Use selectedAsset if available
    if (selectedAsset) {
      const category = selectedAsset.category ? ` - ${selectedAsset.category}` : '';
      return ` (${selectedAsset.ticker}${selectedAsset.name ? ' - ' + selectedAsset.name : ''}${category})`;
    }
    
    // Priority 2: Use coin object
    if (coin && typeof coin === 'object' && coin.symbol) {
      return ` (${coin.symbol}${coin.name ? ' - ' + coin.name : ''})`;
    }
    if (coin && typeof coin === 'string') {
      return ` (${coin})`;
    }
    
    // Priority 3: Use preferred coins list
    if (preferredCoins.length > 0) {
      return ` (${preferredCoins.slice(0, 3).join(', ')}${preferredCoins.length > 3 ? '...' : ''})`;
    }
    return '';
  };

  // Post component for reusability
  const PostItem = ({ post, index, prefix }) => {
    const postKey = `${prefix}-${index}`;
    const isExpanded = expandedPosts[postKey];
    const isRelevant = prefix === 'related' && isRelatedToCoin(post, coin);
    const wordCount = post.content?.split(' ').length || 0;
    const shouldTruncate = wordCount > 20;

    return (
      <div className="mb-4 pb-4 border-b border-border last:border-0 last:pb-0 last:mb-0">
        {/* Post Header */}
        <div className="flex flex-col items-start gap-2 mb-2">
          <h4 className={`font-semibold text-sm break-words flex-1 min-w-0 ${
            prefix === 'related' ? 'text-primary' : 'text-muted-foreground'
          }`}>
            {post.title}
          </h4>
          <div className="flex items-center gap-2 flex-shrink-0">
            <span className="text-xs text-muted-foreground whitespace-nowrap">
              {getRelativeTime(post.time)}
            </span>
            {post.source && post.source !== 'None' && post.source.trim() && (
              <span className="text-xs text-muted-foreground px-2 py-0.5 bg-muted rounded-md whitespace-nowrap">
                {post.source}
              </span>
            )}
            {prefix === 'related' && (
              <span className={`text-xs font-semibold px-2 py-0.5 rounded-md whitespace-nowrap ${
                isRelevant 
                  ? 'bg-green-500/20 text-green-600 dark:text-green-400' 
                  : 'bg-muted text-muted-foreground'
              }`}>
                {isRelevant ? 'Relevant' : 'General'}
              </span>
            )}
          </div>
        </div>

        {/* Reddit Stats */}
        {(post.score !== undefined || post.num_comments !== undefined || post.upvote_ratio !== undefined) && (
          <div className="flex items-center gap-3 mb-2">
            {post.score !== undefined && (
              <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                <span className="font-semibold">↑</span>
                <span>{post.score} upvotes</span>
              </span>
            )}
            {post.num_comments !== undefined && (
              <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                <MessageSquare className="h-3 w-3" />
                <span>{post.num_comments} comments</span>
              </span>
            )}
            {post.upvote_ratio !== undefined && (
              <span className="text-xs text-muted-foreground">
                {Math.round(post.upvote_ratio * 100)}% upvoted
              </span>
            )}
          </div>
        )}

        {/* Post Content */}
        {post.content && post.content !== 'None' && post.content.trim() && (
          <div className="text-sm text-foreground leading-relaxed mb-2">
            {isExpanded || !shouldTruncate
              ? post.content
              : getFirstWords(post.content, 20)}
            
            {shouldTruncate && (
              <button
                onClick={() => toggleExpand(postKey)}
                className="inline-flex items-center gap-1 ml-2 text-primary hover:text-primary/80 font-medium transition-colors"
              >
                {isExpanded ? (
                  <>
                    <span>Show less</span>
                    <ChevronUp className="h-3 w-3" />
                  </>
                ) : (
                  <>
                    <span>Read more</span>
                    <ChevronDown className="h-3 w-3" />
                  </>
                )}
              </button>
            )}
          </div>
        )}

        {/* Post Footer */}
        <div className="flex items-center gap-4">
          {post.permalink && (
            <a
              href={`https://reddit.com${post.permalink}`}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-xs text-primary hover:text-primary/80 transition-colors"
            >
              <ExternalLink className="h-3 w-3" />
              <span>View on Reddit</span>
            </a>
          )}
          {post.url && post.url !== `https://reddit.com${post.permalink}` && !post.url.includes('reddit.com') && (
            <a
              href={post.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-primary transition-colors"
            >
              <ExternalLink className="h-3 w-3" />
              <span>External Link</span>
            </a>
          )}
        </div>

        {/* Comments Section (if available from API) */}
        {isExpanded && post.comments && post.comments.length > 0 && (
          <div className="mt-3 pl-4 border-l-2 border-primary/30">
            <div className="text-xs font-semibold text-muted-foreground mb-2">Comments:</div>
            <ul className="space-y-2">
              {post.comments.map((c, idx) => (
                <li key={idx} className="text-sm text-foreground/90 leading-relaxed">
                  {c.comment || c.body || c}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    );
  };

  return (
    <div>
      <div className="flex items-center justify-between pb-4 border-b border-border">
        <MessageSquare className="h-4 w-4 text-primary" />
        <h3 className="text-base font-bold text-foreground">Reddit Discussion</h3>
      </div>

      {loading ? (
        <div className="text-center py-8 text-muted-foreground">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
          <p className="mt-2">Loading Reddit posts...</p>
        </div>
      ) : error ? (
        <div className="text-center py-8 text-destructive">
          {error}
        </div>
      ) : (
        <>
          {/* Related Posts Section */}
          {displayRelatedPosts.length > 0 && (
            <div className="mb-6">
              <div className="inline-flex items-center gap-2 px-4 py-2 bg-primary/10 text-primary rounded-lg font-bold text-sm mb-4">
                <span>Related Coin Posts</span>
                <span className="text-xs font-normal opacity-80">{getCoinLabel()}</span>
              </div>
              <div className="space-y-0">
                {displayRelatedPosts.map((post, i) => (
                  <PostItem key={i} post={post} index={i} prefix="related" />
                ))}
              </div>
            </div>
          )}

          {/* General Posts Section */}
          {displayGeneralPosts.length > 0 && (
            <div>
              <div className="inline-flex items-center px-4 py-2 bg-muted text-foreground rounded-lg font-bold text-sm mb-4">
                General Posts
              </div>
              <div className="space-y-0">
                {displayGeneralPosts.map((post, i) => (
                  <PostItem key={i} post={post} index={i} prefix="general" />
                ))}
              </div>
            </div>
          )}

          {/* Empty State */}
          {displayRelatedPosts.length === 0 && displayGeneralPosts.length === 0 && (
            <div className="text-center py-8 text-muted-foreground">
              No Reddit posts found.
            </div>
          )}
        </>
      )}
    </div>
  );
} 