import React, { useEffect, useMemo, useState } from 'react';
import { apiService } from '../services/api';
import { Newspaper, ExternalLink, Clock, Loader2, Badge } from 'lucide-react';

export default function NewsSection({ coin, preferredCoins, isStock = false, isForex = false }) {
  const [news, setNews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [expandedNews, setExpandedNews] = useState({});

  const PAGE_SIZE = 5;
  const [relatedPage, setRelatedPage] = useState(1);
  const [generalPage, setGeneralPage] = useState(1);
  const [relatedInput, setRelatedInput] = useState('1');
  const [generalInput, setGeneralInput] = useState('1');
  const [mode, setMode] = useState('related'); // 'related' | 'general'

  /* ----------------------------------------
   * Stable preferredCoins reference (fix flicker)
   * -------------------------------------- */

  // Normalize to a stable string key so parent re-render/new-array won't retrigger effects
  const preferredCoinsKey = useMemo(() => {
    const raw = Array.isArray(preferredCoins) ? preferredCoins : [];

    // normalize + dedupe + sort for stability
    const norm = raw
      .map((s) => (typeof s === 'string' ? s.trim() : ''))
      .filter(Boolean)
      .map((s) => s.toUpperCase());

    const dedup = Array.from(new Set(norm));
    dedup.sort(); // stable order => stable key
    return dedup.join('|');
  }, [preferredCoins]);

  // Memoized normalized preferred list derived from stable key
  const normalizedPreferredCoins = useMemo(() => {
    if (!preferredCoinsKey) return [];
    return preferredCoinsKey.split('|');
  }, [preferredCoinsKey]);

  // Stabilize coin context for deps (avoid coin object identity causing re-fetch)
  const coinSymbolKey = useMemo(() => {
    const sym = coin?.symbol;
    return typeof sym === 'string' ? sym.trim().toUpperCase() : '';
  }, [coin?.symbol]);

  const coinNameKey = useMemo(() => {
    const nm = coin?.name;
    return typeof nm === 'string' ? nm.trim() : '';
  }, [coin?.name]);

  /* ----------------------------------------
   * Fetch News (depends on stable keys only)
   * -------------------------------------- */
  const userMode = "demo";
  useEffect(() => {
    let isMounted = true;
    setLoading(true);
    setError(null);

    const fetchNews = async () => {
      try {
        let newsData = [];

        // Determine market type
        let market = 'crypto';
        if (isStock) market = 'stock';
        else if (isForex) market = 'forex';

        // Build tickers from stable keys
        let tickers = '';

        if (coinSymbolKey) {
          if (isForex) {
            tickers = coinSymbolKey.split('/')[0]; // "EUR/USD" -> "EUR"
          } else {
            tickers = coinSymbolKey;
          }
        } else if (normalizedPreferredCoins.length > 0) {
          if (isForex) {
            tickers = normalizedPreferredCoins.map((sym) => sym.split('/')[0]).join(',');
          } else {
            tickers = normalizedPreferredCoins.join(',');
          }
        }

        console.log('[NewsSection] Fetching news:', {
          isStock,
          isForex,
          coinSymbol: coinSymbolKey,
          coinName: coinNameKey,
          preferredCoins: normalizedPreferredCoins,
          market,
          tickers,
        });

        if (tickers) {
          const response = await apiService.makeRequest(
            `/news/sentiment?tickers=${tickers}&limit=100&sort=LATEST&market=${market}`,
            { method: 'GET' },
            '/api'
          );

          if (response.success && Array.isArray(response.items)) {
            newsData = response.items.map((item) => ({
              headline: item.title || '',
              source: item.source || '',
              time: item.time_published || '',
              url: item.url || '',
              sentiment: item.overall_sentiment_label || 'Neutral',
              sentimentScore: item.overall_sentiment_score || 0,
              authors: item.authors || [],
              summary: item.summary || '',
              bannerImage: item.banner_image || '',
              category: item.category || '',
              tickerSentiments: item.ticker_sentiment || item.ticker_sentiments || [],
            }));
            console.log(`[NewsSection] ${market} news fetched:`, newsData.length, 'articles');
          }
        } else {
          // no tickers => no fetch; keep stable + avoid perpetual loading
          newsData = [];
        }

        // Remove duplicates
        const seenSources = new Set();
        const uniqueNews = newsData.filter((item) => {
          const key = item.source + item.headline;
          if (!seenSources.has(key)) {
            seenSources.add(key);
            return true;
          }
          return false;
        });

        if (isMounted) {
          setNews(uniqueNews);
          setLoading(false);
          console.log('[NewsSection] Final unique news set:', uniqueNews.length, 'articles');
        }
      } catch (err) {
        console.error('Error fetching news:', err);
        if (isMounted) {
          setError('Failed to load news.');
          setLoading(false);
        }
      }
    };

    fetchNews();
    return () => {
      isMounted = false;
    };
  }, [coinSymbolKey, coinNameKey, preferredCoinsKey, isStock, isForex]);

  /* ----------------------------------------
   * Pagination clamp (depends on memoized list)
   * -------------------------------------- */
  useEffect(() => {
    const sortByTimeDesc = (arr) => arr.slice().sort((a, b) => new Date(b.time) - new Date(a.time));
    let rn = [];
    let gn = [];

    if (coinSymbolKey) {
      rn = sortByTimeDesc(news.filter((item) => isRelatedToCoin(item, { symbol: coinSymbolKey, name: coinNameKey })));
      gn = sortByTimeDesc(news.filter((item) => !isRelatedToCoin(item, { symbol: coinSymbolKey, name: coinNameKey })));
    } else if (normalizedPreferredCoins.length > 0) {
      rn = sortByTimeDesc(news.filter(isRelatedToAnyPreferred));
      gn = sortByTimeDesc(news.filter((item) => !isRelatedToAnyPreferred(item)));
    } else {
      rn = [];
      gn = sortByTimeDesc(news);
    }

    const maxRelated = Math.max(1, Math.ceil(rn.length / PAGE_SIZE));
    const maxGeneral = Math.max(1, Math.ceil(gn.length / PAGE_SIZE));

    setRelatedPage((prev) => Math.min(Math.max(prev, 1), maxRelated));
    setGeneralPage((prev) => Math.min(Math.max(prev, 1), maxGeneral));

    setRelatedInput((prev) =>
      String(Math.min(Math.max(parseInt(prev || '1', 10) || 1, 1), maxRelated))
    );
    setGeneralInput((prev) =>
      String(Math.min(Math.max(parseInt(prev || '1', 10) || 1, 1), maxGeneral))
    );
  }, [news, coinSymbolKey, coinNameKey, preferredCoinsKey, normalizedPreferredCoins.length]);

  /* ----------------------------------------
   * Reset paging ONLY when context truly changes (memoized)
   * -------------------------------------- */
  useEffect(() => {
    setRelatedPage(1);
    setGeneralPage(1);
    setRelatedInput('1');
    setGeneralInput('1');
  }, [coinSymbolKey, preferredCoinsKey, isStock, isForex]);

  useEffect(() => {
    if (mode === 'related') {
      setRelatedPage(1);
      setRelatedInput('1');
    } else {
      setGeneralPage(1);
      setGeneralInput('1');
    }
  }, [mode]);

  const getRelativeTime = (isoString) => {
    if (!isoString) return '';

    let dateStr = isoString;
    if (/^\d{8}T\d{6}$/.test(isoString)) {
      dateStr = `${isoString.slice(0, 4)}-${isoString.slice(4, 6)}-${isoString.slice(6, 8)}T${isoString.slice(
        9,
        11
      )}:${isoString.slice(11, 13)}:${isoString.slice(13, 15)}`;
    }

    const now = new Date();
    const postDate = new Date(dateStr);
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

  const getFirstWords = (text, wordCount = 6) => {
    if (!text) return '';
    const words = text.split(' ');
    if (words.length <= wordCount) return text;
    return words.slice(0, wordCount).join(' ') + '...';
  };

  const isRelatedToCoin = (item, coinObj) => {
    if (!coinObj) return false;

    if (item.tickerSentiments && Array.isArray(item.tickerSentiments)) {
      const symbol = coinObj.symbol?.toUpperCase();
      if (symbol) {
        return item.tickerSentiments.some((ts) => {
          const ticker = ts.ticker?.toUpperCase() || '';

          if (isForex && ticker.startsWith('FOREX:')) {
            const tickerCurrency = ticker.replace('FOREX:', '');
            const baseCurrency = symbol.split('/')[0];
            return tickerCurrency === baseCurrency;
          }

          if (!isStock && !isForex && ticker.startsWith('CRYPTO:')) {
            const cryptoSymbol = ticker.replace('CRYPTO:', '');
            return cryptoSymbol === symbol || cryptoSymbol === symbol.replace('USD', '');
          }

          return ticker === symbol;
        });
      }
    }

    const termsToMatch = [];
    if (coinObj.symbol) termsToMatch.push(coinObj.symbol.toUpperCase());
    if (coinObj.name) termsToMatch.push(coinObj.name.toLowerCase());
    if (termsToMatch.length === 0) return false;

    const regex = new RegExp(`(^|[^a-zA-Z0-9])(${termsToMatch.join('|')})([^a-zA-Z0-9]|$)`, 'i');
    return regex.test(item.headline) || regex.test(item.source);
  };

  // ✅ route filters through memoized list
  const isRelatedToAnyPreferred = (item) => {
    return normalizedPreferredCoins.some((symbol) => isRelatedToCoin(item, { symbol }));
  };

  let relatedNews = [];
  let generalNews = [];

  if (coinSymbolKey) {
    relatedNews = news.filter((item) => isRelatedToCoin(item, { symbol: coinSymbolKey, name: coinNameKey }));
    generalNews = news.filter((item) => !isRelatedToCoin(item, { symbol: coinSymbolKey, name: coinNameKey }));

    console.log('[NewsSection] Filtered by coin:', {
      coinSymbol: coinSymbolKey,
      totalNews: news.length,
      relatedCount: relatedNews.length,
      generalCount: generalNews.length,
    });
  } else if (normalizedPreferredCoins.length > 0) {
    relatedNews = news.filter(isRelatedToAnyPreferred);
    generalNews = news.filter((item) => !isRelatedToAnyPreferred(item));

    console.log('[NewsSection] Filtered by preferred coins:', {
      preferredCoins: normalizedPreferredCoins,
      preferredCoinsKey,
      totalNews: news.length,
      relatedCount: relatedNews.length,
      generalCount: generalNews.length,
    });
  } else {
    generalNews = news;
  }

  const sortByTimeDesc = (arr) => arr.slice().sort((a, b) => new Date(b.time) - new Date(a.time));
  relatedNews = sortByTimeDesc(relatedNews);
  generalNews = sortByTimeDesc(generalNews);
  // Demo users only section: 
  if (userMode === "demo") {
    if (relatedNews.length > 6) {
      relatedNews = relatedNews.slice(1, 7);

    }
    if (generalNews.length > 6) {
      generalNews = generalNews.slice(1, 7);
    }
  }
  const hasMoreRelated = userMode === "demo" && relatedNews.length >= 6;
  const hasMoreGeneral = userMode === "demo" && generalNews.length >= 6;

  //
  const relatedTotalPages = Math.max(1, Math.ceil(relatedNews.length / PAGE_SIZE));
  const generalTotalPages = Math.max(1, Math.ceil(generalNews.length / PAGE_SIZE));

  const displayRelatedNews = relatedNews.slice((relatedPage - 1) * PAGE_SIZE, relatedPage * PAGE_SIZE);
  const displayGeneralNews = generalNews.slice((generalPage - 1) * PAGE_SIZE, generalPage * PAGE_SIZE);

  const toggleExpand = (idx) => {
    setExpandedNews((prev) => ({ ...prev, [idx]: !prev[idx] }));
  };

  const renderNewsItem = (n, i, isRelevant = false, keyPrefix = '', locked = false) => {
    const isLongSource = n.source && n.source.split(' ').length > 6;
    const key = `${keyPrefix}${i}`;

    const getSentimentColor = (sentiment) => {
      if (!sentiment) return null;
      const label = sentiment.toLowerCase().replace(/-/g, '');
      if (label.includes('bullish')) return 'bg-green-500';
      if (label.includes('bearish')) return 'bg-red-500';
      if (label.includes('neutral')) return 'bg-gray-500';
      return 'bg-blue-500';
    };

    const formatSentimentLabel = (label) => {
      if (!label) return '';
      return label.replace(/-/g, ' ');
    };

    const formatAuthors = (authors) => {
      if (!authors || !Array.isArray(authors) || authors.length === 0) return '';
      const authorNames = authors.filter((a) => a && !a.startsWith('http'));
      return authorNames.length > 0 ? authorNames.join(', ') : '';
    };

    return (
      <div key={key} className="pb-3 mb-3 border-b border-border last:border-b-0 last:mb-0 last:pb-0">
        <div className="flex items-start gap-2 mb-2 flex-wrap">
          <div className="flex items-center gap-2 flex-1 min-w-0">
            <span className="text-sm font-semibold text-primary truncate" title={n.source}>
              Source: {expandedNews[key] || !isLongSource ? n.source : getFirstWords(n.source, 6)}
            </span>
          </div>
          <div className="flex items-center gap-2 flex-shrink-0">
            <Clock className="h-3 w-3 text-muted-foreground" />
            <span className="text-xs text-muted-foreground whitespace-nowrap">{getRelativeTime(n.time)}</span>
            {isRelevant && (
              <span className="text-xs font-semibold px-2 py-0.5 rounded-md whitespace-nowrap bg-green-500/20 text-green-600 dark:text-green-400">
                Relevant
              </span>
            )}
            {n.sentiment && (
              <span className={`px-2 py-0.5 rounded-md text-xs font-semibold text-white ${getSentimentColor(n.sentiment)}`}>
                {formatSentimentLabel(n.sentiment)}
              </span>

        <div
          key={key}
          className={[
            "pb-3 mb-3 border-b border-border last:border-b-0 last:mb-0 last:pb-0",
            locked ? "relative overflow-hidden rounded-lg" : ""
          ].join(" ")}
        >
          {/* Blurred/dimmed content */}
          <div className={locked ? "pointer-events-none select-none blur-sm opacity-40" : ""}>
            <div className="flex items-start gap-2 mb-2 flex-wrap">
              <div className="flex items-center gap-2 flex-1 min-w-0">
                <span className="text-sm font-semibold text-primary truncate" title={n.source}>
                  Source: {expandedNews[key] || !isLongSource ? n.source : getFirstWords(n.source, 6)}
                </span>
              </div>
              <div className="flex items-center gap-2 flex-shrink-0">
                <Clock className="h-3 w-3 text-muted-foreground" />
                <span className="text-xs text-muted-foreground whitespace-nowrap">
                  {getRelativeTime(n.time)}
                </span>
                {isRelevant && (
                  <span className="text-xs font-semibold px-2 py-0.5 rounded-md whitespace-nowrap bg-green-500/20 text-green-600 dark:text-green-400">
                    Relevant
                  </span>
                )}
                {n.sentiment && (
                  <span className={`px-2 py-0.5 rounded-md text-xs font-semibold text-white ${getSentimentColor(n.sentiment)}`}>
                    {formatSentimentLabel(n.sentiment)}
                  </span>
                )}
              </div>
            </div>

            {n.authors && formatAuthors(n.authors) && (
              <div className="text-xs text-muted-foreground mb-1">
                By {formatAuthors(n.authors)}
              </div>
            )}

        {n.authors && formatAuthors(n.authors) && (
          <div className="text-xs text-muted-foreground mb-1">By {formatAuthors(n.authors)}</div>
        )}

        <div className="inline-flex gap-x-2 text-sm font-medium text-foreground leading-relaxed items-center">
          <Newspaper className="h-4 w-4 text-primary flex-shrink-0" />
          {n.url ? (
            <a
              href={n.url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-primary hover:underline inline-flex items-center gap-1"
            >
              {n.headline}
            </a>
          ) : (
            n.headline
            <div className="inline-flex gap-x-2 text-sm font-medium text-foreground leading-relaxed items-center">
              <Newspaper className="h-4 w-4 text-primary flex-shrink-0" />
              {/* Disable link if locked */}
              {!locked && n.url ? (
                <a href={n.url} target="_blank" rel="noopener noreferrer" className="text-primary hover:underline inline-flex items-center gap-1">
                  {n.headline}
                </a>
              ) : (
                <span className="text-primary">{n.headline}</span>
              )}
            </div>

            {n.summary && (
              <div className="text-xs text-muted-foreground leading-relaxed">
                {n.summary}
              </div>
            )}
          </div>

          {/* Overlay message */}
          {locked && (
            <div className="absolute inset-0 flex items-center justify-center">
              <div className="mx-3 rounded-lg border border-border bg-background/90 px-4 py-3 text-center shadow-sm">
                <div className="text-sm font-semibold text-foreground">
                  🔒 Additional news is available to Premium Only
                </div>
                <div className="text-xs text-muted-foreground mt-1">
                  Upgrade to unlock the full feed.
                </div>
              </div>
            </div>
          )}
        </div>
);

        {n.summary && <div className="text-xs text-muted-foreground leading-relaxed">{n.summary}</div>}
      </div>
    );
  };

  const Pagination = ({ current, total, onChange, inputValue, setInput, totalItems }) => {

    const goPrev = () => onChange(Math.max(1, current - 1));
    const goNext = () => onChange(Math.min(total, current + 1));
    const commitInput = (raw) => {
      const n = parseInt(raw, 10);
      if (!Number.isFinite(n)) return;
      const clamped = Math.min(Math.max(n, 1), total);
      setInput(String(clamped));
      onChange(clamped);
    };
    return (
      <div className="flex items-center flex-wrap gap-2 text-xs mt-4">
        <button
          type="button"
          aria-label="Previous page"
          className="px-2 py-1 rounded border border-border disabled:opacity-50"
          onClick={goPrev}
          disabled={current <= 1}
        >
          Prev
        </button>
        <div className="flex items-center gap-1">
          <span>Page</span>
          <input
            type="number"
            min={1}
            max={total}
            value={inputValue}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') commitInput(e.currentTarget.value);
            }}
            onBlur={(e) => commitInput(e.currentTarget.value)}
            className="w-16 px-2 py-1 rounded border border-border bg-background"
          />
          <span>/ {total}</span>
        </div>
        <span className="text-muted-foreground ml-1">
          Showing {Math.min((current - 1) * PAGE_SIZE + 1, totalItems)} – {Math.min(current * PAGE_SIZE, totalItems)}
        </span>
        <button
          type="button"
          aria-label="Next page"
          className="px-2 py-1 rounded border border-border disabled:opacity-50"
          onClick={goNext}
          disabled={current >= total}
        >
          Next
        </button>
      </div>
    );
  };

  const ModeToggle = () => {
    const isRelated = mode === 'related';
    return (
      <div className="flex items-center">
        <div className="relative inline-flex h-9 rounded-full border border-border bg-background/60 p-1 select-none">
          <div
            className="absolute top-1 bottom-1 w-1/2 rounded-full bg-accent/40 transition-transform"
            style={{ transform: `translateX(${isRelated ? '0%' : '100%'})` }}
          />
          <button
            type="button"
            onClick={() => setMode('related')}
            className={`relative z-10 px-4 py-1 text-xs font-medium rounded-full ${
              isRelated ? 'text-foreground' : 'text-muted-foreground hover:text-foreground'
            }`}
          >
            Related
          </button>
          <button
            type="button"
            onClick={() => setMode('general')}
            className={`relative z-10 px-4 py-1 text-xs font-medium rounded-full ${
              !isRelated ? 'text-foreground' : 'text-muted-foreground hover:text-foreground'
            }`}
          >
            General
          </button>
        </div>
      </div>
    );
  };
  const DemoLockedNotice = () => (
    <div className="mt-4 pt-4 border-t border-border text-xs text-muted-foreground text-center">
      <span className="font-semibold">Demo version</span> — additional news is locked.
      <br />
      Upgrade to access extended coverage and deeper sentiment analysis.
    </div>
  );
  return (
    <>
      <div>
        <div className="flex items-center justify-between pb-4 border-b border-border">
          <div className="flex items-center gap-2">
            <Newspaper className="h-4 w-4 text-foreground" />
            <h3 className="text-base font-bold text-foreground">News</h3>
          </div>
          <ModeToggle />
        </div>

        {loading ? (
          <div className="flex items-center gap-2 text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            <span>Loading news...</span>
          </div>
        ) : error ? (
          <div className="text-red-500">{error}</div>
        ) : news.length === 0 ? (
          <div className="text-muted-foreground">No news found.</div>
        ) : (
          <div className="space-y-4">
            {mode === 'related' ? (
              <div>
                {relatedNews.length === 0 ? (
                  <div className="text-muted-foreground">No news found.</div>
                ) : (
                  <>
                    {displayRelatedNews.map((n, i) => {

                      const locked = userMode === "demo" && hasMoreRelated &&  i + (relatedPage - 1) * PAGE_SIZE === 5;
                      return renderNewsItem(n, i + (relatedPage - 1) * PAGE_SIZE, true, 'related-', locked);
                    }
                      
                      )}
                    <Pagination
                      current={relatedPage}
                      total={relatedTotalPages}
                      onChange={setRelatedPage}
                      inputValue={relatedInput}
                      setInput={setRelatedInput}
                      totalItems={relatedNews.length}
                    />
                  </>
                )}
              </div>
            ) : (
              <div>
                {generalNews.length === 0 ? (
                  <div className="text-muted-foreground">No news found.</div>
                ) : (
                  <>
                    {displayGeneralNews.map((n, i) =>
                      renderNewsItem(n, i + (generalPage - 1) * PAGE_SIZE, false, 'general-')
                    )}
                    <Pagination
                      current={generalPage}
                      total={generalTotalPages}
                      onChange={setGeneralPage}
                      inputValue={generalInput}
                      setInput={setGeneralInput}
                      totalItems={generalNews.length}
                    />
                    {hasMoreGeneral && <DemoLockedNotice />}
                  </>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </>
  );
}
