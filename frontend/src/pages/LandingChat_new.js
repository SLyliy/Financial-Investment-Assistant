import React, { useMemo, useRef, useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiService } from '../services/api';
import NewsSection from '../components/NewsSection';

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
      'Gold': 'GOLD',
      'Bitcoin': 'BTC',
      'Ethereum': 'ETH',
      'US Stocks': 'SPY',
      'Indices': 'VIX'
    };
    return assetMap[assetName] || assetName.toUpperCase();
  };

  // 🔥 新增：获取资产类别
  const getAssetCategory = (assetName) => {
    const categoryMap = {
      'Gold': 'commodity',
      'Bitcoin': 'crypto',
      'Ethereum': 'crypto',
      'US Stocks': 'stock',
      'Indices': 'index'
    };
    return categoryMap[assetName] || 'crypto';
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
      console.log('[LandingChat] Last 3 messages:', backendMessages.slice(-3).map(m => ({
        role: m.role,
        content: m.content.substring(0, 50)
      })));

      const response = await apiService.chatLanding(backendMessages);
      
      console.log('[LandingChat] Backend response:', response);

      const isResponse2 = response?.type === 'response2_asset_overview';
      const isResponse3 = response?.type === 'response3_transition_to_news';

      if (isResponse2) {
        const assetName = response.asset;
        
        setInsight({
          asset: assetName,
          social_card: response.social_card,
          social_explanation: response.social_explanation,
          news_intro: response.news_intro,
          news: response.news,
        });
        
        setSelectedAsset({
          symbol: extractSymbol(assetName),
          name: assetName,
          category: getAssetCategory(assetName)
        });
        
        setShowNews(false);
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
            category: getAssetCategory(assetName)
          });
        }
      }

      // 🔥 Response4: 导航到登录页面
      if (response?.type === 'response4_navigate_login') {
        console.log('[LandingChat] Response4 navigate login detected!', response);
        // 先显示消息，然后导航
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

      const botMessages = [];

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
        // 添加一条新的跟进消息，询问是否继续看新闻
        // 注意：文本不能包含后端 TO_NEWS 阶段的关键词
        botMessages.push({
          role: 'assistant',
          text: 'Would you like to continue and see what\'s happening in the news?',
          chips: [{ label: 'Continue', icon: '→' }],
        });
      }

      // 🔥 3.1 Response3 后添加跟进消息（询问是否登录）
      if (isResponse3) {
        // 添加一条新的跟进消息，询问是否继续
        // 注意：文本不能包含后端 ASK_LOGIN 阶段的关键词
        botMessages.push({
          role: 'assistant',
          text: 'Feel free to browse through the articles. Click Continue when you\'re ready to proceed.',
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
          // 直接使用 actions 作为 chips，不要再添加其他按钮
          lastMsg.chips = response.actions.map((a) => ({
            label: a.label,
            icon: a.icon || '',
            action: a.action,
            path: a.path,
          }));
          // 清除 actions 避免重复渲染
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
      const isNewResponse4 = response?.type === 'response4_ask_login' || 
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
    
    // 🔥 处理导航操作 - 直接点击带有 navigate 动作的按钮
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
    
    // 🔥 Response4 登录按钮 - 直接导航
    if (term === 'Yes, Log In') {
      console.log('[LandingChat] Yes, Log In clicked - navigating to /login');
      navigate('/login');
      return;
    }
    if (term === 'No, Thanks') {
      sendMessage('no');
      return;
    }
    
    // 🔥 Response4.1 功能按钮 - 直接导航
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
    <div className="flex flex-col items-center py-10 gap-8 px-4">
      {/* Header */}
      <div className="text-center space-y-3">
        <div className="flex flex-col items-center gap-3">
          <div className="h-16 w-16 rounded-full bg-blue-600 flex items-center justify-center shadow-md">
            <span className="text-white text-2xl font-bold">SG</span>
          </div>
          <div className="text-3xl font-semibold text-gray-900">SafeGuard</div>
          <div className="text-base text-gray-500">AI Investment Assistant</div>
        </div>
        <p className="text-sm text-gray-500">
          Ask about assets, correlations, news, or strategies.
        </p>
      </div>

      {/* Input */}
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-3xl bg-white rounded-2xl shadow-md border border-gray-100 px-4 py-3 flex items-center gap-3"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Try: Gold, Bitcoin, Ethereum..."
          className="flex-1 outline-none text-gray-800 placeholder:text-gray-400 text-base"
        />
        <button
          type="submit"
          disabled={!canSend}
          className={`h-11 w-11 rounded-full flex items-center justify-center border-2 border-blue-500 text-blue-600 hover:bg-blue-50 transition ${
            !canSend ? 'opacity-50 cursor-not-allowed' : ''
          }`}
        >
          {loading ? (
            <div className="h-5 w-5 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
          ) : (
            <span className="text-xl font-bold">→</span>
          )}
        </button>
      </form>

      {/* Chat */}
      <div
        className="w-full max-w-3xl bg-gray-50 border border-gray-200 rounded-2xl h-[400px] p-4 overflow-y-auto"
        ref={scrollRef}
      >
        {messages.length === 0 && (
          <div className="text-center text-gray-500 text-sm mt-10">
            Start a conversation to see replies here.
          </div>
        )}

        {messages.map((msg, idx) => (
          <MessageBubble key={`${msg.role}-${idx}`} role={msg.role} text={msg.text}>
            {msg.chips && (
              <div className="mt-3 flex flex-wrap gap-2">
                {msg.chips.map((chip, chipIdx) => (
                  <button
                    key={`${chip.label}-${chipIdx}`}
                    type="button"
                    onClick={() => handleSuggestion(chip.label, chip.action, chip.path)}
                    className="px-4 py-2 bg-white text-gray-800 rounded-xl border border-gray-200 shadow-sm hover:-translate-y-0.5 hover:shadow-md transition flex items-center gap-2 text-sm font-medium"
                  >
                    {chip.icon && <span className="text-lg">{chip.icon}</span>}
                    <span>{chip.label}</span>
                  </button>
                ))}
              </div>
            )}

            {/* 只在没有 chips 时才显示 actions */}
            {!msg.chips && msg.actions && (
              <div className="mt-3 flex flex-wrap gap-2">
                {msg.actions.map((a) => (
                  <button
                    key={a.key}
                    type="button"
                    onClick={() => handleSuggestion(a.label, a.action, a.path)}
                    className="px-4 py-2 bg-blue-50 text-blue-700 rounded-xl border border-blue-200 shadow-sm hover:bg-blue-100 transition text-sm font-medium"
                  >
                    {a.label}
                  </button>
                ))}
              </div>
            )}
          </MessageBubble>
        ))}

        {error && (
          <div className="text-red-500 text-sm mt-2 p-3 bg-red-50 rounded-lg border border-red-200">
            {error}
          </div>
        )}
      </div>

      {/* Insight Card (Response2) */}
      {insight && !showNews && (
        <div className="w-full max-w-3xl space-y-4">
          <div className="bg-white border border-gray-200 rounded-2xl shadow-sm p-6">
            <div className="flex items-center justify-between mb-4">
              <div>
                <div className="text-sm text-gray-500 mb-1">Social Score</div>
                <div className="text-4xl font-bold text-gray-900">
                  {insight.social_card?.score}
                </div>
              </div>
              <div className="text-right">
                <div className="text-lg font-semibold text-gray-900 mb-1">
                  {insight.social_card?.asset}
                </div>
                <div className="text-sm text-gray-600">
                  <span className="inline-block px-2 py-1 bg-green-100 text-green-700 rounded mr-2">
                    {insight.social_card?.tone}
                  </span>
                  <span className="inline-block px-2 py-1 bg-blue-100 text-blue-700 rounded">
                    {insight.social_card?.intensity}
                  </span>
                </div>
              </div>
            </div>
            <div className="text-sm text-gray-700 leading-relaxed">
              {insight.social_explanation}
            </div>
          </div>

          <div className="bg-white border border-gray-200 rounded-2xl shadow-sm p-6">
            <div className="text-sm text-gray-600 mb-3">{insight.news_intro}</div>
            <ul className="space-y-2">
              {insight.news.map((item, i) => (
                <li key={i} className="text-gray-800 text-sm border-l-2 border-blue-500 pl-3 py-1">
                  {item}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* 🔥 News Section (Response3) */}
      {showNews && selectedAsset && (
        <div className="w-full max-w-3xl bg-white border border-gray-200 rounded-2xl shadow-sm overflow-hidden">
          <div className="bg-gradient-to-r from-blue-500 to-blue-600 text-white px-6 py-4">
            <h2 className="text-xl font-semibold mb-1">
              News for {selectedAsset.name}
            </h2>
            <p className="text-sm text-blue-100">
              Real-time market news and sentiment analysis
            </p>
          </div>
          <div className="p-6">
            <NewsSection
              coin={selectedAsset}
              preferredCoins={[selectedAsset.symbol]}
              isStock={selectedAsset.category === 'stock'}
              isForex={selectedAsset.category === 'forex'}
            />
          </div>
        </div>
      )}
    </div>
  );
}