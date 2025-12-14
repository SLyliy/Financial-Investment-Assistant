import React, { useMemo, useRef, useState } from 'react';
import { apiService } from '../services/api';

/* ----------------------------------------
 * Message Bubble
 * -------------------------------------- */
function MessageBubble({ role, text, children }) {
  const base =
    'max-w-[80%] px-4 py-3 rounded-2xl shadow-sm text-sm leading-relaxed whitespace-pre-wrap break-words';
  const styles =
    role === 'user'
      ? 'bg-blue-600 text-white ml-auto rounded-br-sm'
      : 'bg-white text-gray-800 border border-gray-200 rounded-bl-sm';

  return (
    <div className={`flex ${role === 'user' ? 'justify-end' : 'justify-start'} mb-3`}>
      <div className={`${base} ${styles}`}>
        {text}
        {children}
      </div>
    </div>
  );
}

/* ----------------------------------------
 * Main Component
 * -------------------------------------- */
export default function LandingChat_new() {
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([]); // { role, text, chips?, actions? }
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [insight, setInsight] = useState(null);
  const scrollRef = useRef(null);

  const canSend = useMemo(() => input.trim().length > 0 && !loading, [input, loading]);

  const scrollToBottom = () => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  };

  /* ----------------------------------------
   * Core send logic
   * -------------------------------------- */
  const sendMessage = async (text) => {
    const content = text.trim();
    if (!content) return;

    const userMsg = { role: 'user', text: content };
    const nextMessages = [...messages, userMsg];

    setMessages(nextMessages);
    setInput('');
    setError('');
    setLoading(true);
    setInsight(null);

    try {
      const backendMessages = nextMessages.map((m) => ({
        role: m.role,
        content: m.text || '',
      }));

      const response = await apiService.chatLanding(backendMessages);

      /* ----------------------------------------
       * Handle Response2 insight card
       * -------------------------------------- */
      const isResponse2 =
        response?.type === 'response2_asset_overview' || response?.type === 'asset_overview';

      if (isResponse2) {
        setInsight({
          asset: response.asset,
          social_card: response.social_card,
          social_explanation: response.social_explanation,
          news_intro: response.news_intro,
          news: response.news,
        });
      }

      /* ----------------------------------------
       * Build assistant messages
       * -------------------------------------- */
      const botMessages = [];

      // Main reply
      if (response?.reply) {
        botMessages.push({
          role: 'assistant',
          text: response.reply,
        });
      }

      // Asset chips (Response1.1)
      if (response?.type === 'response1_1_select_asset' && response?.assets) {
        botMessages.push({
          role: 'assistant',
          text: '',
          chips: response.assets.map((a) => ({
            label: a.label || a.key,
            icon: a.icon || '',
          })),
        });
      }

      // CTA only (Response3 / Response4)
      if (response?.cta && response?.type !== 'response2_asset_overview') {
        botMessages.push({
          role: 'assistant',
          text: '',
          chips: [
            { label: 'Yes', icon: 'Y' },
            { label: 'No', icon: 'N' },
          ],
        });
      }

      // Actions (Response5 - profile encouragement)
      if (response?.actions?.length) {
        botMessages.push({
          role: 'assistant',
          text: '',
          actions: response.actions,
        });
      }

      // Fallback
      if (botMessages.length === 0) {
        botMessages.push({
          role: 'assistant',
          text: response?.content || response?.message || 'No reply received.',
        });
      }

      setMessages((prev) => [...prev, ...botMessages]);
      setTimeout(scrollToBottom, 50);
    } catch (e) {
      setError(e?.message || 'Failed to send message.');
    } finally {
      setLoading(false);
    }
  };

  /* ----------------------------------------
   * Form handlers
   * -------------------------------------- */
  const handleSubmit = (e) => {
    e.preventDefault();
    if (canSend) sendMessage(input);
  };

  // chip / action / yes-no all go through here
  const handleSuggestion = (term) => {
    if (term === 'Create Profile') {
      sendMessage('yes');
      return;
    }
    if (term === 'Not Now') {
      sendMessage('no');
      return;
    }
    sendMessage(term);
  };

  /* ----------------------------------------
   * Render
   * -------------------------------------- */
  return (
    <div className="flex flex-col items-center py-10 gap-8">
      {/* Header */}
      <div className="text-center space-y-3">
        <div className="flex flex-col items-center gap-3">
          <div className="h-16 w-16 rounded-full bg-blue-600 flex items-center justify-center shadow-md">
            <span className="text-white text-2xl font-bold">SG</span>
          </div>
          <div className="text-3xl font-semibold text-gray-900">SafeGuard</div>
          <div className="text-base text-gray-500">AI Investment Assistant</div>
        </div>
        <p className="text-sm text-gray-500">Ask about assets, correlations, news, or strategies.</p>
      </div>

      {/* Input */}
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
        >
          {loading ? (
            <div className="h-5 w-5 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
          ) : (
            <span>{'>'}</span>
          )}
        </button>
      </form>

      {/* Chat */}
      <div
        className="w-full max-w-3xl bg-gray-50 border border-gray-200 rounded-2xl h-[360px] p-4 overflow-y-auto"
        ref={scrollRef}
      >
        {messages.length === 0 && (
          <div className="text-center text-gray-500 text-sm mt-10">
            Start a conversation to see replies here.
          </div>
        )}

        {messages.map((msg, idx) => (
          <MessageBubble key={`${msg.role}-${idx}`} role={msg.role} text={msg.text}>
            {/* Chips */}
            {msg.chips && (
              <div className="mt-3 flex flex-wrap gap-2">
                {msg.chips.map((chip) => (
                  <button
                    key={`${chip.label}-${chip.icon}`}
                    type="button"
                    onClick={() => handleSuggestion(chip.label)}
                    className="px-3 py-2 bg-white text-gray-800 rounded-xl border border-gray-200 shadow-sm hover:-translate-y-0.5 hover:shadow transition flex items-center gap-2 text-sm"
                  >
                    {chip.icon && <span>{chip.icon}</span>}
                    <span>{chip.label}</span>
                  </button>
                ))}
              </div>
            )}

            {/* Actions */}
            {msg.actions && (
              <div className="mt-3 flex flex-wrap gap-2">
                {msg.actions.map((a) => (
                  <button
                    key={a.key}
                    type="button"
                    onClick={() => handleSuggestion(a.key === 'start_profile' ? 'yes' : 'no')}
                    className="px-3 py-2 bg-blue-50 text-blue-700 rounded-xl border border-blue-200 shadow-sm hover:bg-blue-100 transition text-sm"
                  >
                    {a.label}
                  </button>
                ))}
              </div>
            )}
          </MessageBubble>
        ))}

        {error && <div className="text-red-500 text-sm mt-2 whitespace-pre-wrap">{error}</div>}
      </div>

      {/* Insight Card (Response2 only) */}
      {insight && (
        <div className="w-full max-w-3xl space-y-4">
          <div className="bg-white border border-gray-200 rounded-2xl shadow-sm p-4 flex items-center gap-4">
            <div className="flex-1">
              <div className="text-sm text-gray-500">Social Score - {insight.social_card?.asset}</div>
              <div className="text-3xl font-semibold text-gray-900">{insight.social_card?.score}</div>
              <div className="text-sm text-gray-600">
                Tone: {insight.social_card?.tone} - Intensity: {insight.social_card?.intensity}
              </div>
            </div>
            <div className="text-sm text-gray-700 max-w-xs">{insight.social_explanation}</div>
          </div>

          <div className="bg-white border border-gray-200 rounded-2xl shadow-sm p-4">
            <div className="text-sm text-gray-500 mb-2">{insight.news_intro}</div>
            <ul className="space-y-2">
              {insight.news.map((item, i) => (
                <li
                  key={i}
                  className="text-gray-800 text-sm border-b border-gray-100 pb-2 last:border-b-0 last:pb-0"
                >
                  - {item}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
