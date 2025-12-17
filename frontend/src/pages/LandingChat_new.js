import React, { useMemo, useRef, useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiService } from '../services/api';
import NewsSection from '../components/NewsSection';
import { FaBitcoin, FaRobot } from 'react-icons/fa';

// Picture Resource - 图片资源
import sendBtn from '../picture/send_btn.png';

// ✅ Memoized NewsSection (reduce unnecessary rerenders / flicker)
const MemoNewsSection = React.memo(NewsSection);

/* ----------------------------------------
 * Message Bubble
 * -------------------------------------- */
function MessageBubble({ role, text, children }) {
  const isUser = role === 'user';
  const hasText = Boolean(text && String(text).trim().length > 0);
  const isCardOnly = !isUser && !hasText && Boolean(children);

  // ✅ 用户气泡：自适应宽度，不强制断词
  // ✅ AI气泡：固定最大宽度，可以断词和换行
  const bubbleBase = isUser
    ? 'inline-block px-6 py-4 rounded-[26px] text-base leading-relaxed shadow-[0_18px_45px_rgba(5,8,20,0.55)] transition-all duration-300'
    : 'w-fit max-w-[88%] md:max-w-[76%] lg:max-w-[64%] px-6 py-4 rounded-[26px] text-base leading-relaxed shadow-[0_18px_45px_rgba(5,8,20,0.55)] transition-all duration-300';

  const bubbleStyles = isUser
    ? 'bg-white/[0.06] text-gray-100 border border-white/[0.10] backdrop-blur'
    : // ✅ 内部颜色：蓝黑 -> 黑（边框不变）
      'bg-gradient-to-br from-[#2d4a9e] via-[#1e2a5e] to-[#0f1629] text-white border border-[#3c6aff]/30 whitespace-pre-wrap break-words';

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-6`}>
      <div className={`flex items-start gap-3 ${isUser ? 'flex-row-reverse' : ''}`}>
        {!isUser && (
          <div className="w-11 h-11 rounded-3xl bg-white/10 border border-white/20 flex items-center justify-center shadow-inner shadow-blue-900/40 backdrop-blur">
            <FaRobot className="text-lg text-white" />
          </div>
        )}

        <div
          className={`${isCardOnly ? 'w-full max-w-[95%] md:max-w-[90%] lg:max-w-[82%]' : bubbleBase} ${
            isCardOnly ? 'bg-transparent border-0 shadow-none p-0' : bubbleStyles
          }`}
        >
          {hasText ? text : null}
          {children}
        </div>
      </div>
    </div>
  );
}

function SentimentMiniCard({ card }) {
  const symbol = card?.symbol || card?.asset || '';
  const latest = typeof card?.latest === 'number' ? card.latest : Number(card?.latest || 0);
  const average = typeof card?.average === 'number' ? card.average : Number(card?.average || 0);
  const articles = typeof card?.articles === 'number' ? card.articles : Number(card?.articles || 0);

  const labelRaw = (card?.label || 'neutral').toString().toLowerCase();
  const labelDisplay = card?.latest_text?.match(/\(([^)]+)\)/)?.[1] || (labelRaw ? labelRaw[0].toUpperCase() + labelRaw.slice(1) : 'Neutral');

  const labelColor =
    labelRaw === 'positive'
      ? 'text-green-400'
      : labelRaw === 'negative'
        ? 'text-red-400'
        : 'text-yellow-400';

  const trendIcon = (card?.trend_icon || 'flat').toString().toLowerCase();
  const trendGlyph = trendIcon === 'up' ? '↗' : trendIcon === 'down' ? '↘' : '→';
  const trendColor = trendIcon === 'up' ? 'text-green-400' : trendIcon === 'down' ? 'text-red-400' : 'text-white/55';

  const latestText = card?.latest_text || `${latest.toFixed(3)} (${labelDisplay})`;
  const averageText = card?.average_text || average.toFixed(3);
  const articlesText = card?.articles_text || String(articles);

  return (
    <div className="w-full max-w-[520px] rounded-2xl border border-white/10 bg-white/[0.06] backdrop-blur px-5 py-4 shadow-[0_18px_45px_rgba(5,8,20,0.45)]">
      <div className="flex items-center justify-between gap-4">
        <div className="text-white font-semibold text-lg tracking-wide">{symbol}</div>
        <div className="flex items-center gap-2 text-sm">
          <span className="text-white/60">Latest:</span>
          <span className={`font-semibold ${labelColor}`}>{latestText}</span>
          <span className={`font-semibold ${trendColor}`}>{trendGlyph}</span>
        </div>
      </div>

      <div className="mt-2 flex items-center justify-between text-sm">
        <div className="flex items-center gap-2">
          <span className="text-white/60">Average:</span>
          <span className="text-white font-medium">{averageText}</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-white/60">Articles:</span>
          <span className="text-white font-medium">{articlesText}</span>
        </div>
      </div>
    </div>
  );
}

function SentimentCard({ card }) {
  const symbol = card?.symbol || card?.asset || '';
  const latest = typeof card?.latest === 'number' ? card.latest : Number(card?.latest || 0);
  const average = typeof card?.average === 'number' ? card.average : Number(card?.average || 0);
  const articles = typeof card?.articles === 'number' ? card.articles : Number(card?.articles || 0);

  const labelRaw = (card?.label || 'neutral').toString().toLowerCase();
  const labelDisplay =
    card?.latest_text?.match(/\(([^)]+)\)/)?.[1] ||
    (labelRaw ? labelRaw[0].toUpperCase() + labelRaw.slice(1) : 'Neutral');

  const latestText = card?.latest_text || `${latest.toFixed(3)} (${labelDisplay})`;
  const averageText = card?.average_text || average.toFixed(3);
  const articlesText = card?.articles_text || String(articles);

  const labelColor =
    labelRaw === 'positive'
      ? 'text-green-400'
      : labelRaw === 'negative'
        ? 'text-red-400'
        : 'text-yellow-400';

  const trendIcon = (card?.trend_icon || 'flat').toString().toLowerCase();
  const trendGlyph = trendIcon === 'up' ? '↗' : trendIcon === 'down' ? '↘' : '→';
  const trendColor =
    trendIcon === 'up' ? 'text-green-400' : trendIcon === 'down' ? 'text-red-400' : 'text-white/55';

  return (
    <div className="w-full max-w-[780px] rounded-[28px] bg-gradient-to-br from-[#2d4a9e] via-[#1e2a5e] to-[#0f1629] px-8 py-7 shadow-[0_26px_70px_rgba(5,8,20,0.60)]">
      <div className="flex items-center justify-between gap-4">
        <div className="text-white font-semibold text-xl tracking-wide">{symbol}</div>
        <div className="flex items-center gap-2 text-sm">
          <span className="text-white/60">Latest:</span>
          <span className={`font-semibold ${labelColor}`}>{latestText}</span>
          <span className={`font-semibold ${trendColor}`}>{trendGlyph}</span>
        </div>
      </div>

      <div className="mt-3 flex items-center justify-between text-sm">
        <div className="flex items-center gap-2">
          <span className="text-white/60">Average:</span>
          <span className="text-white font-medium">{averageText}</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-white/60">Articles:</span>
          <span className="text-white font-medium">{articlesText}</span>
        </div>
      </div>
    </div>
  );
}

/* ----------------------------------------
 * Main Component
 * -------------------------------------- */
export default function LandingChat_new() {
  const navigate = useNavigate();
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [insight, setInsight] = useState(null);
  const scrollRef = useRef(null);

  const [selectedAsset, setSelectedAsset] = useState(null);
  const [showNews, setShowNews] = useState(false);

  const canSend = useMemo(() => input.trim().length > 0 && !loading, [input, loading]);

  const scrollToBottom = () => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  };

  // 🔥 自动滚动
  useEffect(() => {
    scrollToBottom();
  }, [messages, insight, showNews]);

  // 🔥 辅助函数：从资产名称提取符号
  const extractSymbol = (assetName) => {
    const assetMap = {
      Gold: 'GOLD',
      Bitcoin: 'BTC',
      Ethereum: 'ETH',
      'US Stocks': 'SPY',
      Indices: 'VIX',
    };
    return assetMap[assetName] || assetName.toUpperCase();
  };

  // 🔥 新增：获取资产类别
  const getAssetCategory = (assetName) => {
    const categoryMap = {
      Gold: 'commodity',
      Bitcoin: 'crypto',
      Ethereum: 'crypto',
      'US Stocks': 'stock',
      Indices: 'index',
    };
    return categoryMap[assetName] || 'crypto';
  };

  // ✅ Shared panel height (chat + news aligned)
  const panelStyle = useMemo(
    () => ({
      height: 'calc(100vh - 140px)',
      minHeight: 760,
    }),
    []
  );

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

    const isContinueCommand = content.toLowerCase() === 'continue';
    if (!isContinueCommand) {
      setInsight(null);
      setShowNews(false);
    }

    try {
      const backendMessages = nextMessages.map((m) => ({
        role: m.role,
        content: m.text || '',
      }));

      console.log('[LandingChat] Sending messages count:', backendMessages.length);
      console.log(
        '[LandingChat] Last 3 messages:',
        backendMessages.slice(-3).map((m) => ({
          role: m.role,
          content: m.content.substring(0, 50),
        }))
      );

      const response = await apiService.chatLanding(backendMessages);

      console.log('[LandingChat] Backend response:', response);

      const botMessages = [];

      const isResponse2 = response?.type === 'response2_asset_overview';
      const isResponse3 = response?.type === 'response3_transition_to_news';

      if (isResponse2) {
        const assetName = response.asset;

        setInsight({
          asset: assetName,
          social_card: response.social_card,
          social_explanation: response.social_explanation,
        });

        setSelectedAsset({
          symbol: extractSymbol(assetName),
          name: assetName,
          category: getAssetCategory(assetName),
        });

        setShowNews(false);

        if (response.social_card) {
          botMessages.push({
            role: 'assistant',
            text: '',
            social_card: response.social_card,
          });
        }

        if (response.social_explanation) {
          botMessages.push({
            role: 'assistant',
            text: response.social_explanation,
          });
        }

      }

      if (isResponse3) {
        console.log('[LandingChat] Response3 detected, showing news');
        setInsight(null);
        setShowNews(true);

        if (response.asset) {
          const assetName = response.asset;
          setSelectedAsset({
            symbol: extractSymbol(assetName),
            name: assetName,
            category: getAssetCategory(assetName),
          });
        }
      }

      // 🔥 Response4a: 导航到登录页面
      if (response?.type === 'response4_navigate_login') {
        console.log('[LandingChat] Response4 navigate login detected!', response);
        const navPath = response?.path || '/login';
        setTimeout(() => {
          console.log('[LandingChat] Now navigating to:', navPath);
          navigate(navPath);
        }, 1500);
      }

      // 🔥 Response4.1: 导航到 Dashboard
      if (response?.type === 'response4_1_navigate_dashboard') {
        console.log('[LandingChat] Response4.1 navigate dashboard detected!', response);
        const navPath = response?.path || '/dashboard';
        setTimeout(() => {
          console.log('[LandingChat] Now navigating to:', navPath);
          navigate(navPath);
        }, 1500);
      }

      // 🔥 Response4.1: 导航到 AI Chat
      if (response?.type === 'response4_1_navigate_ai_chat') {
        console.log('[LandingChat] Response4.1 navigate AI Chat detected!', response);
        const navPath = response?.path || '/ai-chat';
        setTimeout(() => {
          console.log('[LandingChat] Now navigating to:', navPath);
          navigate(navPath);
        }, 1500);
      }

      // 1. 主要回复文本
      if (response?.reply) {
        botMessages.push({
          role: 'assistant',
          text: response.reply,
        });
      }

      // 2. Asset chips (Response1.1)
      if (response?.type === 'response1_1_select_asset' && response?.assets) {
        const lastMsg = botMessages[botMessages.length - 1];
        if (lastMsg) {
          lastMsg.chips = response.assets.map((a) => ({
            label: a.label || a.key,
            icon: a.icon || '',
          }));
        } else {
          botMessages.push({
            role: 'assistant',
            text: '',
            chips: response.assets.map((a) => ({
              label: a.label || a.key,
              icon: a.icon || '',
            })),
          });
        }
      }

      // 🔥 3. Response2 后添加跟进消息（带 Continue 按钮）
      if (isResponse2) {
        botMessages.push({
          role: 'assistant',
          text: 'Would you like to continue?',
          chips: [{ label: 'Continue', icon: '→' }],
        });
      }

      // 🔥 3.1 Response3 后添加跟进消息（询问是否登录）
      if (isResponse3) {
        botMessages.push({
          role: 'assistant',
          text: "Feel free to browse through the articles. Click Continue when you're ready to proceed.",
          chips: [{ label: 'Continue', icon: '→' }],
        });
      }

      // 🔥 3.2 其他需要 Continue 的情况
      if (response?.type === 'waiting_user_confirmation') {
        const lastMsg = botMessages[botMessages.length - 1];
        if (lastMsg) {
          lastMsg.chips = lastMsg.chips || [];
          lastMsg.chips.push({ label: 'Continue', icon: '→' });
        }
      }

      // 🔥 4. Response4 登录询问 - 只显示 actions 中的按钮
      if (response?.type === 'response4_ask_login' && response?.actions) {
        const lastMsg = botMessages[botMessages.length - 1];
        if (lastMsg) {
          lastMsg.chips = response.actions.map((a) => ({
            label: a.label,
            icon: a.icon || '',
            action: a.action,
            path: a.path,
          }));
          lastMsg.actions = null;
        }
      }

      // 🔥 5. Response4.1 其他功能 - 功能按钮
      if (response?.type === 'response4_1_other_features' && response?.features) {
        const lastMsg = botMessages[botMessages.length - 1];
        if (lastMsg) {
          lastMsg.chips = response.features.map((f) => ({
            label: f.label,
            icon: f.icon || '',
            action: f.action,
            path: f.path,
          }));
        }
      }

      // 🔥 6. Response4.1 重新选择资产
      if (response?.type === 'response4_1_restart' && response?.assets) {
        const lastMsg = botMessages[botMessages.length - 1];
        if (lastMsg) {
          lastMsg.chips = response.assets.map((a) => ({
            label: a.label || a.key,
            icon: a.icon || '',
          }));
        }
      }

      // 7. Yes/No buttons (旧逻辑 - 排除新的 Response4 类型)
      const isNewResponse4 =
        response?.type === 'response4_ask_login' ||
        response?.type === 'response4_1_other_features' ||
        response?.type === 'response4_1_restart';
      if (response?.cta && !isResponse2 && response?.type !== 'waiting_user_confirmation' && !isNewResponse4) {
        const lastMsg = botMessages[botMessages.length - 1];
        if (lastMsg && !lastMsg.chips) {
          lastMsg.chips = [
            { label: 'Yes', icon: '✓' },
            { label: 'No', icon: '✗' },
          ];
        }
      }

      // 8. Actions (Response5 - 排除新的 Response4 类型)
      if (response?.actions?.length && !isNewResponse4) {
        const lastMsg = botMessages[botMessages.length - 1];
        if (lastMsg && !lastMsg.actions) {
          lastMsg.actions = response.actions;
        }
      }

      // 兜底
      if (botMessages.length === 0) {
        botMessages.push({
          role: 'assistant',
          text: response?.content || response?.message || 'No reply received.',
        });
      }

      setMessages((prev) => [...prev, ...botMessages]);
    } catch (e) {
      console.error('[LandingChat] Error:', e);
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

  const handleSuggestion = (term, action, path) => {
    console.log('[LandingChat] Clicked:', term, 'Action:', action, 'Path:', path);

    if (action === 'navigate' && path) {
      console.log('[LandingChat] Direct navigation to:', path);
      navigate(path);
      return;
    }

    if (term === 'Continue') {
      sendMessage('continue');
      return;
    }
    if (term === 'Create Profile') {
      sendMessage('yes');
      return;
    }
    if (term === 'Not Now') {
      sendMessage('no');
      return;
    }

    if (term === 'Yes, Log In') {
      console.log('[LandingChat] Yes, Log In clicked - navigating to /login');
      navigate('/login');
      return;
    }
    if (term === 'No, Thanks') {
      sendMessage('no');
      return;
    }

    if (term === 'Go to Dashboard') {
      console.log('[LandingChat] Go to Dashboard clicked - navigating to /dashboard');
      navigate('/dashboard');
      return;
    }
    if (term === 'View Calendar') {
      console.log('[LandingChat] View Calendar clicked - navigating to /calendar');
      navigate('/calendar');
      return;
    }
    if (term === 'Ask about another asset') {
      sendMessage('another asset');
      return;
    }
    if (term === 'Try AI Chat') {
      console.log('[LandingChat] Try AI Chat clicked - navigating to /ai-chat');
      navigate('/ai-chat');
      return;
    }
    sendMessage(term);
  };

  /* ----------------------------------------
   * Render
   * -------------------------------------- */
  return (
    <div className="min-h-screen w-full relative overflow-hidden bg-[#030615]">
      {/* 背景柔光（web 版，铺满大屏） */}
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute -top-48 -left-48 w-[720px] h-[720px] rounded-full bg-blue-600/18 blur-[110px]" />
        <div className="absolute -bottom-56 -right-56 w-[760px] h-[760px] rounded-full bg-indigo-500/14 blur-[120px]" />
        <div className="absolute inset-0 bg-gradient-to-b from-[#070b1d] via-[#040616] to-[#02030c]" />
      </div>

      {/* ✅ Web container: wide + centered */}
      <div className="relative z-10 mx-auto w-full max-w-7xl px-6 lg:px-10 py-20">
        {/* -------------- Empty state (web) -------------- */}
        {messages.length === 0 ? (
          <div className="flex flex-col items-start w-full max-w-4xl mx-auto">
            {/* Brand - 使用与导航栏完全相同的样式，整体放大 */}
            <div className="flex items-center gap-4 mb-8">
              <FaBitcoin className="text-[30px] text-indigo-500 drop-shadow-[0_0_10px_rgba(102,126,234,0.5)]" />
              <span className="text-[30px] leading-[1.2] font-bold bg-gradient-to-r from-[#5b7adb] to-[#3d5fa8] bg-clip-text text-transparent">
                Safe Guard
              </span>
            </div>

            {/* Main title */}
            <div className="text-white text-[30px] leading-[1.2] font-semibold tracking-tight mb-8">
              Hello! How can I assist you today?
            </div>

            {/* Assistant intro card 1 */}
            <div className="w-full max-w-4xl mb-5">
              <div
                className={
                  'rounded-[28px] border border-white/10 bg-gradient-to-br from-[#2d4a9e] via-[#1e2a5e] to-[#0f1629] ' +
                  'shadow-[0_30px_80px_rgba(0,0,0,0.55)] p-7 flex gap-4 items-center'
                }
              >
                <div className="w-14 h-14 rounded-[20px] bg-white/15 border border-white/20 flex items-center justify-center backdrop-blur flex-shrink-0">
                  <span className="text-white text-xl font-semibold">AI</span>
                </div>
                <div className="text-white/95 text-lg leading-snug">
                  I can provide insights into market risks, probabilities, and financial scenarios.
                </div>
              </div>
            </div>

            {/* Assistant intro card 2 */}
            <div className="w-full max-w-4xl mb-10">
              <div
                className={
                  'rounded-[28px] border border-white/10 bg-gradient-to-br from-[#1a2332] via-[#141821] to-[#0a0c12] ' +
                  'shadow-[0_30px_80px_rgba(0,0,0,0.55)] p-7 flex gap-4 items-center'
                }
              >
                <div className="w-14 h-14 rounded-[20px] bg-white/15 border border-white/20 flex items-center justify-center backdrop-blur flex-shrink-0">
                  <span className="text-white text-xl font-semibold">AI</span>
                </div>
                <div className="text-white/95 text-lg leading-snug">
                  I can show you news, social sentiment, and price charts tailored to your risk profile.
                </div>
              </div>
            </div>

            {/* Search bar */}
            <form
              onSubmit={handleSubmit}
              className="w-full max-w-4xl rounded-[28px] border border-white/10 bg-white/[0.06] backdrop-blur px-6 py-5 flex items-center gap-3 shadow-[0_22px_60px_rgba(0,0,0,0.55)] mb-6"
            >
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Try: Gold, Bitcoin, Ethereum..."
                className="flex-1 outline-none text-white placeholder:text-white/40 text-lg bg-transparent"
              />
              <button
                type="submit"
                disabled={!canSend}
                className={`w-12 h-12 rounded-full flex items-center justify-center transition ${
                  !canSend ? 'opacity-40 cursor-not-allowed' : 'hover:bg-white/[0.07]'
                }`}
              >
                {loading ? (
                  <div className="h-5 w-5 border-2 border-white/80 border-t-transparent rounded-full animate-spin" />
                ) : (
                  <img src={sendBtn} alt="Send" className="h-6 w-6 object-contain" />
                )}
              </button>
            </form>

            {/* Quick assets */}
            <div className="flex flex-wrap justify-center gap-3 mb-6">
              {['Gold', 'Bitcoin', 'Ethereum', 'US Stocks', 'Indices'].map((a) => (
                <button
                  key={a}
                  type="button"
                  onClick={() => sendMessage(a)}
                  className="px-5 py-3 rounded-full border border-white/12 bg-white/[0.04] text-white/90 hover:bg-white/[0.07] transition text-base"
                >
                  {a}
                </button>
              ))}
            </div>
          </div>
        ) : (
          /* -------------- Chat state (web) -------------- */
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
            {/* Left: Chat column */}
            <div className={`${showNews ? 'lg:col-span-6' : 'lg:col-span-12'}`}>
              {/* Chat card */}
              <div
                className="rounded-[30px] border border-white/10 bg-white/[0.06] backdrop-blur shadow-[0_28px_80px_rgba(0,0,0,0.55)] overflow-hidden flex flex-col"
                style={panelStyle}
              >
                {/* Chat header */}
                <div className="px-6 py-5 border-b border-white/10 flex items-center gap-3">
                  <div className="w-11 h-11 rounded-2xl bg-white/10 border border-white/15 flex items-center justify-center backdrop-blur">
                    <FaBitcoin className="text-white/90 text-lg" />
                  </div>
                  <div>
                    <div className="text-white font-semibold text-lg leading-tight">SafeGuard</div>
                    <div className="text-white/55 text-sm">AI Investment Assistant</div>
                  </div>
                </div>

                {/* Messages (flex-1 scroll area) */}
                <div className="px-6 py-6 flex-1 min-h-0">
                  <div
                    ref={scrollRef}
                    className="h-full overflow-y-auto pr-2"
                    style={{ scrollbarGutter: 'stable' }}
                  >
                    {messages.map((msg, idx) => (
                      <MessageBubble key={`${msg.role}-${idx}`} role={msg.role} text={msg.text}>
                        {msg.social_card && (
                          <div className="mt-1">
                            <SentimentCard card={msg.social_card} />
                          </div>
                        )}
                        {msg.chips && (
                          <div className="mt-4 flex flex-nowrap gap-2 overflow-x-auto pb-1">
                            {msg.chips.map((chip, chipIdx) => (
                              <button
                                key={`${chip.label}-${chipIdx}`}
                                type="button"
                                onClick={() => handleSuggestion(chip.label, chip.action, chip.path)}
                                className="shrink-0 px-4 py-2 rounded-full border border-white/12 bg-white/[0.05] text-white/90 hover:bg-white/[0.08] transition flex items-center gap-2 text-sm font-medium whitespace-nowrap"
                              >
                                {chip.icon && <span className="text-base">{chip.icon}</span>}
                                <span>{chip.label}</span>
                              </button>
                            ))}
                          </div>
                        )}

                        {!msg.chips && msg.actions && (
                          <div className="mt-4 flex flex-wrap gap-2">
                            {msg.actions.map((a) => (
                              <button
                                key={a.key}
                                type="button"
                                onClick={() => handleSuggestion(a.label, a.action, a.path)}
                                className="px-4 py-2 rounded-full border border-white/12 bg-white/[0.05] text-white/90 hover:bg-white/[0.08] transition text-sm font-medium"
                              >
                                {a.label}
                              </button>
                            ))}
                          </div>
                        )}
                      </MessageBubble>
                    ))}

                    {error && (
                      <div className="text-red-200 text-sm mt-2 p-4 bg-red-500/15 rounded-2xl border border-red-500/20">
                        {error}
                      </div>
                    )}
                  </div>
                </div>

                {/* Input (fixed bottom) */}
                <div className="px-6 pb-6">
                  <form
                    onSubmit={handleSubmit}
                    className="w-full rounded-[28px] border border-white/10 bg-white/[0.06] backdrop-blur px-5 py-4 flex items-center gap-3 shadow-[0_22px_60px_rgba(0,0,0,0.55)]"
                  >
                    <input
                      value={input}
                      onChange={(e) => setInput(e.target.value)}
                      placeholder="Message..."
                      className="flex-1 outline-none text-white placeholder:text-white/40 text-base bg-transparent"
                    />
                    <button
                      type="submit"
                      disabled={!canSend}
                      className={`w-12 h-12 rounded-full flex items-center justify-center transition ${
                        !canSend ? 'opacity-40 cursor-not-allowed' : 'hover:bg-white/[0.07]'
                      }`}
                    >
                      {loading ? (
                        <div className="h-5 w-5 border-2 border-white/80 border-t-transparent rounded-full animate-spin" />
                      ) : (
                        <img src={sendBtn} alt="Send" className="h-6 w-6 object-contain" />
                      )}
                    </button>
                  </form>
                </div>
              </div>
            </div>

            {/* Right: News column (only when showNews=true) */}
            {showNews && (
              <div className="lg:col-span-6">
                <div
                  className="rounded-[30px] border border-white/10 bg-white/[0.06] backdrop-blur shadow-[0_28px_80px_rgba(0,0,0,0.55)] overflow-hidden flex flex-col"
                  style={panelStyle}
                >
                  <div className="px-6 py-5 border-b border-white/10 flex items-center justify-between">
                    <div className="text-white font-semibold">News</div>
                    {selectedAsset?.name && <div className="text-white/60 text-sm">{selectedAsset.name}</div>}
                  </div>

                  {/* ✅ News scroll area aligned with chat */}
                  <div className="p-4 flex-1 min-h-0">
                    <div className="h-full overflow-y-auto pr-2" style={{ scrollbarGutter: 'stable' }}>
                      <MemoNewsSection
                        coin={selectedAsset}
                        isStock={selectedAsset?.category === 'stock'}
                        isForex={selectedAsset?.category === 'forex'}
                        visible={showNews}
                      />
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
