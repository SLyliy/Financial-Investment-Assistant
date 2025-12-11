import React, { useMemo, useRef, useState } from 'react';
import { apiService } from '../services/api';

const DEFAULT_CHIPS = [
  { label: 'Gold' },
  { label: 'Bitcoin' },
  { label: 'Ethereum' },
  { label: 'US Stocks' },
  { label: 'Indices' },
];

function MessageBubble({ role, text }) {
  const base =
    'max-w-[80%] px-4 py-3 rounded-2xl shadow-sm text-sm leading-relaxed whitespace-pre-wrap break-words';
  const styles =
    role === 'user'
      ? 'bg-blue-600 text-white ml-auto rounded-br-sm'
      : 'bg-white text-gray-800 border border-gray-200 rounded-bl-sm';
  return (
    <div className={`flex ${role === 'user' ? 'justify-end' : 'justify-start'} mb-3`}>
      <div className={`${base} ${styles}`}>{text}</div>
    </div>
  );
}

export default function LandingChat_new() {
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [assetChips, setAssetChips] = useState(DEFAULT_CHIPS);
  const [insight, setInsight] = useState(null);
  const scrollRef = useRef(null);

  const canSend = useMemo(() => input.trim().length > 0 && !loading, [input, loading]);

  const scrollToBottom = () => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  };

  const sendMessage = async (text) => {
    const content = text.trim();
    if (!content) return;

    const userMsg = { role: 'user', text: content };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setError('');
    setLoading(true);
    setInsight(null);

    try {
      const response = await apiService.chatLanding(content);
      // Update chip list if backend returns a curated set
      if (Array.isArray(response?.assets) && response.assets.length > 0) {
        setAssetChips(
          response.assets.map((a) => ({
            label: a.label || a.key || a,
            icon: a.icon || '',
          }))
        );
      }

      // Structured insight block (social + news)
      if (response?.type === 'asset_overview') {
        setInsight({
          asset: response.asset,
          social_card: response.social_card,
          social_explanation: response.social_explanation,
          news_intro: response.news_intro,
          news: response.news,
        });
      }

      const botMessages = [];
      if (response?.reply) botMessages.push(response.reply);
      if (response?.social_explanation) botMessages.push(response.social_explanation);
      if (response?.news_intro) botMessages.push(response.news_intro);

      if (botMessages.length === 0) {
        botMessages.push(response?.content || response?.message || 'No reply received.');
      }

      setMessages((prev) => [
        ...prev,
        ...botMessages.map((text) => ({ role: 'assistant', text })),
      ]);
      setTimeout(scrollToBottom, 50);
    } catch (e) {
      setError(e?.message || 'Failed to send message.');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (canSend) {
      sendMessage(input);
    }
  };

  const handleSuggestion = (term) => {
    setInput(term);
    sendMessage(term);
  };

  return (
    <div className="flex flex-col items-center py-10 gap-8">
      <div className="text-center space-y-3">
        <div className="flex flex-col items-center gap-3">
          <div className="h-16 w-16 rounded-full bg-blue-600 flex items-center justify-center shadow-md">
            <span className="text-white text-2xl font-bold">✓</span>
          </div>
          <div className="text-3xl font-semibold text-gray-900">SafeGuard</div>
          <div className="text-base text-gray-500">AI Investment Assistant</div>
        </div>
        <p className="text-sm text-gray-500">
          Ask about assets, correlations, news, or strategies.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="w-full max-w-3xl bg-white rounded-2xl shadow-md border border-gray-100 px-4 py-3 flex items-center gap-3"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Gold, Bitcoin, Dollar"
          className="flex-1 outline-none text-gray-800 placeholder:text-gray-400 text-base"
        />
        <button
          type="submit"
          disabled={!canSend}
          className={`h-11 w-11 rounded-full flex items-center justify-center border border-blue-500 text-blue-600 hover:bg-blue-50 transition ${
            !canSend ? 'opacity-50 cursor-not-allowed' : ''
          }`}
          aria-label="Send"
        >
          {loading ? (
            <div className="h-5 w-5 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
          ) : (
            <svg
              xmlns="http://www.w3.org/2000/svg"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-5 w-5"
            >
              <circle cx="11" cy="11" r="8" />
              <line x1="21" y1="21" x2="16.65" y2="16.65" />
            </svg>
          )}
        </button>
      </form>

      <div className="w-full max-w-3xl flex flex-wrap gap-3">
        {assetChips.map((chip) => (
          <button
            key={chip.label}
            type="button"
            onClick={() => handleSuggestion(chip.label)}
            className="px-4 py-2 bg-white text-gray-800 rounded-xl border border-gray-200 shadow-sm hover:-translate-y-0.5 hover:shadow transition flex items-center gap-2"
          >
            {chip.icon && <span>{chip.icon}</span>}
            <span>{chip.label}</span>
          </button>
        ))}
      </div>

      <div className="w-full max-w-3xl bg-gray-50 border border-gray-200 rounded-2xl h-[360px] p-4 overflow-y-auto" ref={scrollRef}>
        {messages.length === 0 && (
          <div className="text-center text-gray-500 text-sm mt-10">
            Start a conversation to see replies here.
          </div>
        )}
        {messages.map((msg, idx) => (
          <MessageBubble key={`${msg.role}-${idx}`} role={msg.role} text={msg.text} />
        ))}
        {error && <div className="text-red-500 text-sm mt-2">{error}</div>}
      </div>

      {insight && (
        <div className="w-full max-w-3xl space-y-4">
          <div className="bg-white border border-gray-200 rounded-2xl shadow-sm p-4 flex items-center gap-4">
            <div className="flex-1">
              <div className="text-sm text-gray-500">Social Score — {insight.social_card?.asset}</div>
              <div className="text-3xl font-semibold text-gray-900">{insight.social_card?.score ?? '—'}</div>
              <div className="text-sm text-gray-600">
                Tone: {insight.social_card?.tone || '—'} · Intensity: {insight.social_card?.intensity || '—'}
              </div>
            </div>
            <div className="text-sm text-gray-700 max-w-xs">
              {insight.social_explanation}
            </div>
          </div>

          <div className="bg-white border border-gray-200 rounded-2xl shadow-sm p-4">
            <div className="text-sm text-gray-500 mb-2">{insight.news_intro}</div>
            <ul className="space-y-2">
              {(insight.news || []).map((item, i) => (
                <li key={i} className="text-gray-800 text-sm border-b border-gray-100 pb-2 last:border-b-0 last:pb-0">
                  • {item}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
