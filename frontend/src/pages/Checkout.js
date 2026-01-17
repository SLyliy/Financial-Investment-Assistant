import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { useLocation, useNavigate, Link } from 'react-router-dom';
import { FaArrowLeft, FaCheck, FaLock } from 'react-icons/fa';
import { paymentService } from '../services/paymentService';

// ============================================================================
// Main Checkout Component
// ============================================================================
const Checkout = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { plan, billingCycle: initialBillingCycle, influencerCode } = location.state || {};

  const [selectedBilling, setSelectedBilling] = useState(initialBillingCycle || 'monthly');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // 套餐信息
  const planDetails = {
    basic: {
      name: 'Basic',
      plan_key: 'basic',
      monthlyPrice: 1990,
      yearlyPrice: 14900,
      monthlyPerMonth: 1990,
      yearlyPerMonth: 1242,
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
      plan_key: 'premium',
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
  const billingText = isYearly ? '/year' : '/month';
  const savingsPercent = Math.round((1 - currentPlan.yearlyPrice / (currentPlan.monthlyPrice * 12)) * 100);

  // ✅ 处理 Stripe Checkout 支付
  const handleCheckout = async () => {
    try {
      setLoading(true);
      setError(null);

      const planKey = isYearly ? `${currentPlan.plan_key}_yearly` : `${currentPlan.plan_key}_monthly`;
      
      console.log('Creating Stripe Checkout Session for:', planKey);

      // ✅ 调用后端创建 Checkout Session
      const token = localStorage.getItem('cryptoai_access_token') || 
                    localStorage.getItem('access_token');

      if (!token) {
        throw new Error('Please login first');
      }

      const response = await fetch(
        `${import.meta.env.VITE_API_BASE || 'http://localhost:8000'}/v1/stripe/create-checkout-session`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`
          },
          body: JSON.stringify({
            plan_key: planKey,
            success_url: `${window.location.origin}/payment/success?session_id={CHECKOUT_SESSION_ID}`,
            cancel_url: `${window.location.origin}/payment/cancel`
          })
        }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to create checkout session');
      }

      const data = await response.json();

      if (data.success && data.session_url) {
        console.log('Redirecting to Stripe Checkout:', data.session_url);
        // ✅ 跳转到 Stripe Checkout 页面
        window.location.href = data.session_url;
      } else {
        throw new Error('Invalid response from server');
      }

    } catch (err) {
      console.error('Checkout error:', err);
      setError(err.message || 'Failed to initialize payment. Please try again.');
      setLoading(false);
    }
  };

  if (!plan) {
    navigate('/pricing');
    return null;
  }

  return (
    <div className="min-h-screen flex">
      {/* 左侧深色区域 */}
      <div className="w-full md:w-[45%] bg-gradient-to-br from-[#0f0f23] via-[#1a1a2e] to-[#16213e] p-8 md:p-12 flex flex-col">
        <div className="flex-1">
          <div className="mb-12">
            <Link
              to="/pricing"
              className="inline-flex items-center gap-2 text-gray-400 hover:text-white transition-colors"
            >
              <FaArrowLeft />
              <span>Return to Pricing</span>
            </Link>
          </div>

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

          <motion.div 
            className="mb-8" 
            initial={{ opacity: 0, y: 20 }} 
            animate={{ opacity: 1, y: 0 }} 
            transition={{ duration: 0.5, delay: 0.1 }}
          >
            <h3 className="text-gray-400 text-sm font-medium mb-4">Plan details</h3>
            <div className="grid grid-cols-2 gap-3">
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
                  USD ${(currentPlan.monthlyPrice / 100).toFixed(2)} /mo
                </span>
              </button>
              
              <button 
                onClick={() => setSelectedBilling('yearly')} 
                className={`p-4 rounded-xl border-2 text-left transition-all ${
                  selectedBilling === 'yearly' 
                    ? 'border-white bg-white/5' 
                    : 'border-white/20 hover:border-white/40'
                }`}
              >
                <span className="block text-white font-semibold mb-1">Annual billing</span>
                <span className="inline-block bg-[#667eea]/20 text-[#667eea] text-xs font-semibold px-2 py-0.5 rounded mb-1">
                  SAVE {savingsPercent}%
                </span>
                <span className="block text-gray-400 text-sm">
                  USD ${(currentPlan.yearlyPerMonth / 100).toFixed(2)} /mo
                </span>
              </button>
            </div>
          </motion.div>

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
              {isYearly && <span className="ml-2 text-green-400">(Save {savingsPercent}%)</span>}
            </p>
            <ul className="space-y-2">
              {currentPlan.features.map((feature, index) => (
                <li key={index} className="flex items-center gap-2 text-gray-300 text-sm">
                  <FaCheck className="text-green-400 flex-shrink-0" />
                  <span>{feature}</span>
                </li>
              ))}
            </ul>
          </motion.div>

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

      {/* 右侧白色区域 - 支付按钮 */}
      <div className="hidden md:flex w-[55%] bg-white p-8 md:p-12 flex-col">
        <motion.div 
          className="max-w-md mx-auto w-full flex-1 flex flex-col justify-center" 
          initial={{ opacity: 0, x: 20 }} 
          animate={{ opacity: 1, x: 0 }} 
          transition={{ duration: 0.5, delay: 0.2 }}
        >
          <h2 className="text-2xl font-bold text-gray-900 mb-8">Ready to subscribe?</h2>

          <div className="space-y-4">
            <div className="space-y-3">
              <p className="text-sm font-semibold text-gray-600">Choose a payment method</p>
              <div className="space-y-3">
                <button
                  type="button"
                  onClick={handleCheckout}
                  className="w-full py-4 rounded-lg font-semibold text-white bg-gradient-to-r from-green-500 to-emerald-600 hover:from-green-600 hover:to-emerald-700 transition-all"
                >
                  Pay with card
                </button>
                <button
                  type="button"
                  onClick={() => {}}
                  className="w-full py-4 rounded-lg font-semibold text-white bg-gradient-to-r from-green-500 to-emerald-600 hover:from-green-600 hover:to-emerald-700 transition-all"
                >
                  PayPal
                </button>
                <button
                  type="button"
                  onClick={() => {}}
                  className="w-full py-4 rounded-lg font-semibold text-white bg-gradient-to-r from-green-500 to-emerald-600 hover:from-green-600 hover:to-emerald-700 transition-all"
                >
                  Google Pay
                </button>
              </div>
            </div>

            {error && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                <p className="text-red-600 text-sm">{error}</p>
              </div>
            )}

            <button 
              onClick={() => navigate('/pricing')} 
              className="w-full py-4 border border-gray-300 rounded-lg font-semibold text-gray-700 hover:bg-gray-50 transition-all"
            >
              Go back
            </button>
          </div>

          <div className="mt-8 space-y-4">
            <div className="flex items-center justify-center gap-2 text-gray-400 text-sm">
              <FaLock />
              <span>Secure payment powered by Stripe</span>
            </div>

            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <p className="text-sm text-blue-800 text-center">
                💡 You will be redirected to Stripe's secure checkout page to complete your payment.
              </p>
            </div>

            <p className="text-xs text-gray-500 text-center">
              By continuing, you agree to our{' '}
              <Link to="/terms" className="text-blue-600 hover:underline">Terms of Service</Link>
              {' '}and{' '}
              <Link to="/privacy" className="text-blue-600 hover:underline">Privacy Policy</Link>
            </p>
          </div>
        </motion.div>
      </div>
    </div>
  );
};

export default Checkout;
