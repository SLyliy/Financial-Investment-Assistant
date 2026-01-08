import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { useLocation, useNavigate, Link } from 'react-router-dom';
import { FaArrowLeft, FaCreditCard, FaPaypal, FaGoogle, FaCheck, FaLock } from 'react-icons/fa';
import { SiGooglepay } from 'react-icons/si';

const Checkout = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { plan, billingCycle: initialBillingCycle, influencerCode } = location.state || {};

  // 如果没有选择套餐，重定向到 Pricing 页面
  useEffect(() => {
    if (!plan) {
      navigate('/pricing');
    }
  }, [plan, navigate]);

  // 支付方式状态
  const [paymentMethod, setPaymentMethod] = useState('card'); // 'card' | 'googlepay' | 'paypal'
  const [isProcessing, setIsProcessing] = useState(false);
  const [selectedBilling, setSelectedBilling] = useState(initialBillingCycle || 'monthly'); // 'monthly' | 'yearly'

  // 套餐信息
  const planDetails = {
    basic: {
      name: 'Basic',
      monthlyPrice: 1999, // cents
      yearlyPrice: 14900, // cents
      monthlyPerMonth: 1999, // 月付时每月价格
      yearlyPerMonth: 1242, // 年付时每月价格 (14900/12)
      features: [
        'Unlimited News Analysis',
        'Unlimited Social Media Analyses',
        'Real-time Price Updates',
        'Priority Email Support',
        'Custom Watchlists',
        'Price Alerts'
      ]
    },
    premium: {
      name: 'Premium',
      monthlyPrice: 4999,
      yearlyPrice: 47900,
      monthlyPerMonth: 4999,
      yearlyPerMonth: 3992,
      features: [
        'All Basic Features',
        'Advanced Analysis Modules',
        'API Access',
        'Custom Integrations',
        'Priority Support'
      ]
    }
  };

  const currentPlan = planDetails[plan] || planDetails.basic;
  const isYearly = selectedBilling === 'yearly';
  const priceInCents = isYearly ? currentPlan.yearlyPrice : currentPlan.monthlyPrice;
  const priceDisplay = (priceInCents / 100).toFixed(2);
  const monthlyPriceDisplay = isYearly 
    ? (currentPlan.yearlyPerMonth / 100).toFixed(2) 
    : (currentPlan.monthlyPerMonth / 100).toFixed(2);
  const billingText = isYearly ? '/year' : '/month';
  
  // 计算节省百分比
  const savingsPercent = Math.round((1 - currentPlan.yearlyPrice / (currentPlan.monthlyPrice * 12)) * 100);

  // 处理支付
  const handlePayment = async () => {
    setIsProcessing(true);
    
    // 模拟支付处理
    setTimeout(() => {
      setIsProcessing(false);
      // 跳转到成功页面或 dashboard
      navigate('/dashboard', { 
        state: { 
          paymentSuccess: true, 
          plan: plan,
          billingCycle: selectedBilling 
        } 
      });
    }, 2000);
  };

  if (!plan) return null;

  return (
    <div className="min-h-screen flex">
      {/* 左侧深色区域 - 账单信息 */}
      <div className="w-full md:w-[45%] bg-gradient-to-br from-[#0f0f23] via-[#1a1a2e] to-[#16213e] p-8 md:p-12 flex flex-col">
        <div className="flex-1">
          {/* Logo / 返回 */}
          <div className="mb-12">
            <Link 
              to="/pricing" 
              className="inline-flex items-center gap-2 text-gray-400 hover:text-white transition-colors"
            >
              <FaArrowLeft />
              <span>Return to Pricing</span>
            </Link>
          </div>

          {/* 标题 */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
          >
            <h1 className="text-2xl text-gray-400 mb-2">Subscribe to SafeGuard</h1>
            <div className="flex items-baseline gap-2 mb-8">
              <span className="text-5xl font-bold text-white">${priceDisplay}</span>
              <span className="text-gray-400 text-xl">{billingText}</span>
            </div>
          </motion.div>

          {/* Plan Details - 月付/年付切换 */}
          <motion.div
            className="mb-8"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.1 }}
          >
            <h3 className="text-gray-400 text-sm font-medium mb-4">Plan details</h3>
            <div className="grid grid-cols-2 gap-3">
              {/* Monthly billing */}
              <button
                onClick={() => setSelectedBilling('monthly')}
                className={`p-4 rounded-xl border-2 text-left transition-all ${
                  selectedBilling === 'monthly'
                    ? 'border-white bg-white/5'
                    : 'border-white/20 hover:border-white/40'
                }`}
              >
                <span className="block text-white font-semibold mb-1">Monthly billing</span>
                <span className="text-gray-400 text-sm">
                  USD ${(currentPlan.monthlyPrice / 100).toFixed(2)} seat/mo
                </span>
              </button>

              {/* Annual billing */}
              <button
                onClick={() => setSelectedBilling('yearly')}
                className={`p-4 rounded-xl border-2 text-left transition-all relative ${
                  selectedBilling === 'yearly'
                    ? 'border-white bg-white/5'
                    : 'border-white/20 hover:border-white/40'
                }`}
              >
                <span className="block text-white font-semibold mb-1">Annual billing</span>
                {/* Save badge */}
                <span className="inline-block bg-[#667eea]/20 text-[#667eea] text-xs font-semibold px-2 py-0.5 rounded mb-1">
                  SAVE {savingsPercent}%
                </span>
                <span className="block text-gray-400 text-sm">
                  USD ${(currentPlan.yearlyPerMonth / 100).toFixed(2)} seat/mo
                </span>
              </button>
            </div>
          </motion.div>

          {/* 套餐详情 */}
          <motion.div
            className="bg-white/5 border border-white/10 rounded-xl p-6 mb-8"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.2 }}
          >
            <div className="flex justify-between items-center mb-4">
              <span className="text-white font-semibold text-lg">{currentPlan.name} Plan</span>
              <span className="text-white font-bold">${priceDisplay}</span>
            </div>
            <p className="text-gray-400 text-sm mb-4">
              Billed {isYearly ? 'yearly' : 'monthly'}
              {isYearly && (
                <span className="ml-2 text-green-400">(Save {savingsPercent}%)</span>
              )}
            </p>
            
            {/* 功能列表 */}
            <ul className="space-y-2">
              {currentPlan.features.map((feature, index) => (
                <li key={index} className="flex items-center gap-2 text-gray-300 text-sm">
                  <FaCheck className="text-green-400 flex-shrink-0" />
                  <span>{feature}</span>
                </li>
              ))}
            </ul>
          </motion.div>

          {/* Influencer Code 显示 */}
          {influencerCode && (
            <motion.div
              className="bg-green-500/10 border border-green-500/30 rounded-xl p-4"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.2 }}
            >
              <p className="text-green-400 text-sm">
                <span className="font-semibold">Influencer code applied:</span> {influencerCode}
              </p>
            </motion.div>
          )}

          {/* 底部链接 */}
          <div className="mt-auto pt-8">
            <div className="flex items-center gap-4 text-sm text-gray-500">
              <span>Powered by <span className="font-semibold text-gray-400">SafeGuard</span></span>
            </div>
            <div className="flex gap-4 mt-2 text-xs text-gray-500">
              <Link to="/terms" className="hover:text-gray-300 transition-colors">Terms</Link>
              <Link to="/privacy" className="hover:text-gray-300 transition-colors">Privacy</Link>
            </div>
          </div>
        </div>
      </div>

      {/* 右侧白色区域 - 支付方式 */}
      <div className="hidden md:flex w-[55%] bg-white p-8 md:p-12 flex-col">
        <motion.div
          className="max-w-md mx-auto w-full flex-1"
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.5, delay: 0.2 }}
        >
          <h2 className="text-2xl font-bold text-gray-900 mb-8">Select a payment method</h2>

          {/* 支付方式选择 */}
          <div className="space-y-4 mb-8">
            {/* 银行卡 */}
            <label 
              className={`flex items-center gap-4 p-4 border-2 rounded-xl cursor-pointer transition-all ${
                paymentMethod === 'card' 
                  ? 'border-[#667eea] bg-[#667eea]/5' 
                  : 'border-gray-200 hover:border-gray-300'
              }`}
            >
              <input
                type="radio"
                name="paymentMethod"
                value="card"
                checked={paymentMethod === 'card'}
                onChange={(e) => setPaymentMethod(e.target.value)}
                className="w-5 h-5 text-[#667eea]"
              />
              <div className="flex items-center gap-3">
                <div className="w-10 h-7 bg-gray-100 rounded flex items-center justify-center">
                  <FaCreditCard className="text-gray-600" />
                </div>
                <span className="font-medium text-gray-900">Card</span>
              </div>
            </label>

            {/* Google Pay + PayPal */}
            <label 
              className={`flex items-center gap-4 p-4 border-2 rounded-xl cursor-pointer transition-all ${
                paymentMethod === 'googlepay' 
                  ? 'border-[#667eea] bg-[#667eea]/5' 
                  : 'border-gray-200 hover:border-gray-300'
              }`}
            >
              <input
                type="radio"
                name="paymentMethod"
                value="googlepay"
                checked={paymentMethod === 'googlepay'}
                onChange={(e) => setPaymentMethod(e.target.value)}
                className="w-5 h-5 text-[#667eea]"
              />
              <div className="flex items-center gap-3">
                <div className="flex items-center gap-2">
                  <div className="w-10 h-7 bg-gray-100 rounded flex items-center justify-center">
                    <SiGooglepay className="text-gray-700 text-xl" />
                  </div>
                  <div className="w-16 h-7 bg-[#0070ba] rounded flex items-center justify-center">
                    <span className="text-white text-xs font-bold">PayPal</span>
                  </div>
                </div>
              </div>
            </label>
          </div>

          {/* 卡片信息表单 (仅当选择 Card 时显示) */}
          {paymentMethod === 'card' && (
            <motion.div
              className="space-y-4 mb-8"
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              transition={{ duration: 0.3 }}
            >
              {/* 卡号 */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Card number
                </label>
                <input
                  type="text"
                  placeholder="1234 1234 1234 1234"
                  className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#667eea]/50 focus:border-[#667eea] text-gray-900"
                />
              </div>

              {/* 有效期和 CVC */}
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Expiration date
                  </label>
                  <input
                    type="text"
                    placeholder="MM / YY"
                    className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#667eea]/50 focus:border-[#667eea] text-gray-900"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Security code
                  </label>
                  <input
                    type="text"
                    placeholder="CVC"
                    className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#667eea]/50 focus:border-[#667eea] text-gray-900"
                  />
                </div>
              </div>

              {/* 持卡人姓名 */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Cardholder name
                </label>
                <input
                  type="text"
                  placeholder="Full name on card"
                  className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#667eea]/50 focus:border-[#667eea] text-gray-900"
                />
              </div>

              {/* 国家/地区 */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Country or region
                </label>
                <select
                  className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#667eea]/50 focus:border-[#667eea] text-gray-900 bg-white"
                >
                  <option value="US">United States</option>
                  <option value="CN">China</option>
                  <option value="GB">United Kingdom</option>
                  <option value="AU">Australia</option>
                  <option value="CA">Canada</option>
                  <option value="JP">Japan</option>
                  <option value="SG">Singapore</option>
                </select>
              </div>
            </motion.div>
          )}

          {/* 条款说明 */}
          <p className="text-sm text-gray-500 mb-6">
            By continuing, you allow SafeGuard to charge your payment method for this payment and future payments in accordance with their terms.
          </p>

          {/* 链接 */}
          <p className="text-sm text-gray-500 mb-8">
            You can review important information on their{' '}
            <Link to="/terms" className="text-[#667eea] hover:underline">Terms of Service</Link>
            {' '}and{' '}
            <Link to="/privacy" className="text-[#667eea] hover:underline">Privacy Policy</Link>
            {' '}pages.
          </p>

          {/* 提交按钮 */}
          <motion.button
            onClick={handlePayment}
            disabled={isProcessing}
            className={`w-full py-4 rounded-lg font-semibold text-white transition-all flex items-center justify-center gap-2 ${
              isProcessing 
                ? 'bg-gray-400 cursor-not-allowed' 
                : 'bg-gray-900 hover:bg-gray-800'
            }`}
            whileHover={!isProcessing ? { scale: 1.01 } : {}}
            whileTap={!isProcessing ? { scale: 0.99 } : {}}
          >
            {isProcessing ? (
              <>
                <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                Processing...
              </>
            ) : (
              <>
                <FaLock className="text-sm" />
                Continue
              </>
            )}
          </motion.button>

          {/* 返回按钮 */}
          <button
            onClick={() => navigate('/pricing')}
            className="w-full mt-4 py-4 border border-gray-300 rounded-lg font-semibold text-gray-700 hover:bg-gray-50 transition-all"
          >
            Go back
          </button>

          {/* 安全提示 */}
          <div className="mt-8 flex items-center justify-center gap-2 text-gray-400 text-sm">
            <FaLock />
            <span>Secure payment powered by SafeGuard</span>
          </div>
        </motion.div>
      </div>

      {/* 移动端右侧内容 */}
      <div className="md:hidden fixed inset-0 bg-white z-50 p-6 overflow-y-auto" style={{ display: 'none' }}>
        {/* 移动端版本可以后续添加 */}
      </div>
    </div>
  );
};

export default Checkout;
