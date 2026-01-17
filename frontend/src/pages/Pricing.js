import React from 'react';
import { motion } from 'framer-motion';
import { FaCheck, FaBitcoin, FaCrown, FaRocket } from 'react-icons/fa';

const Pricing = () => {
  const pricingTiers = [
    {
      id: 'free',
      name: 'Free',
      price: '$0',
      period: 'forever',
      description: 'Perfect for getting started',
      icon: <FaBitcoin />,
      features: [
        'Access to 3 coins',
        'Basic market data',
        'Real-time price updates',
        'Email support'
      ],
      buttonText: 'Get Started',
      buttonVariant: 'secondary',
      popular: false
    },
    {
      id: 'pro',
      name: 'Pro',
      price: '$14.99',
      period: 'per month',
      description: 'For serious crypto enthusiasts',
      icon: <FaRocket />,
      features: [
        'Access to up to 10 coins',
        'Advanced market data',
        'Real-time price updates',
        'Priority email support',
        'Custom watchlists',
        'Price alerts'
      ],
      buttonText: 'Start Pro Trial',
      buttonVariant: 'primary',
      popular: true
    },
    {
      id: 'premium',
      name: 'Premium',
      price: '$29.99',
      period: 'per month',
      description: 'For professional traders',
      icon: <FaCrown />,
      features: [
        'Access to 50 coins',
        'All market data',
        'Real-time price updates',
        'Priority support',
        'Custom watchlists',
        'Price alerts',
        'Advanced analytics',
        'API access'
      ],
      buttonText: 'Start Premium Trial',
      buttonVariant: 'primary',
      popular: false
    }
  ];

  const handlePlanSelect = (planId) => {
    // TODO: Implement plan selection logic
    console.log(`Selected plan: ${planId}`);
    // You can add payment processing logic here
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#0f0f23] via-[#1a1a2e] to-[#16213e] py-20 px-4 text-white">
      <div className="container mx-auto max-w-7xl">
        {/* Header Section */}
        <motion.div 
          className="text-center mb-20"
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8 }}
        >
          <h1 className="text-5xl md:text-6xl font-bold mb-5 bg-gradient-to-r from-[#667eea] to-[#764ba2] bg-clip-text text-transparent">
            Choose Your Plan
          </h1>
          <p className="text-xl text-muted-foreground max-w-2xl mx-auto">
            Select the perfect plan for your cryptocurrency tracking needs
          </p>
        </motion.div>

        {/* Pricing Cards */}
        <motion.div 
          className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 mb-20 max-w-7xl mx-auto"
          initial={{ opacity: 0, y: 50 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.2 }}
        >
          {pricingTiers.map((tier, index) => (
            <motion.div
              key={tier.id}
              className={`relative bg-white/5 border rounded-3xl p-8 backdrop-blur-sm transition-all overflow-hidden ${
                tier.popular 
                  ? 'border-[#667eea] border-2 bg-white/8 scale-105' 
                  : 'border-white/10 hover:bg-white/8'
              }`}
              initial={{ opacity: 0, y: 30 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.3 + index * 0.1 }}
              whileHover={{ y: -10, scale: tier.popular ? 1.05 : 1.02 }}
            >
              {/* Gradient top border */}
              <div className={`absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-[#667eea] to-[#764ba2] ${tier.popular ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'} transition-opacity`} />
              
              {tier.popular && (
                <div className="absolute -top-3 left-1/2 -translate-x-1/2 bg-gradient-to-r from-[#667eea] to-[#764ba2] text-white px-5 py-2 rounded-full text-sm font-semibold z-10">
                  Most Popular
                </div>
              )}

              <div className="text-center mb-8">
                <div className="w-16 h-16 bg-gradient-to-br from-[#667eea] to-[#764ba2] rounded-full flex items-center justify-center mx-auto mb-5 text-2xl">
                  {tier.icon}
                </div>
                <h3 className="text-3xl font-bold mb-3 text-white">{tier.name}</h3>
                <p className="text-muted-foreground">{tier.description}</p>
              </div>

              <div className="text-center mb-8 py-5 border-b border-white/10">
                <div className="flex items-baseline justify-center gap-1">
                  <span className="text-5xl font-bold text-white">{tier.price}</span>
                  <span className="text-muted-foreground">/{tier.period}</span>
                </div>
              </div>

              <div className="mb-8">
                <ul className="space-y-4">
                  {tier.features.map((feature, featureIndex) => (
                    <motion.li
                      key={featureIndex}
                      className="flex items-center text-gray-200"
                      initial={{ opacity: 0, x: -20 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ duration: 0.4, delay: 0.5 + featureIndex * 0.1 }}
                    >
                      <FaCheck className="text-green-400 mr-3 flex-shrink-0 text-lg" />
                      <span>{feature}</span>
                    </motion.li>
                  ))}
                </ul>
              </div>

              <motion.button
                className={`w-full py-4 px-8 text-lg font-semibold rounded-xl border-none cursor-pointer transition-all uppercase tracking-wide ${
                  tier.buttonVariant === 'primary'
                    ? 'bg-gradient-to-r from-[#667eea] to-[#764ba2] text-white hover:from-[#5a6fd8] hover:to-[#6a4190] hover:shadow-lg hover:shadow-[#667eea]/30'
                    : 'bg-white/10 text-white border border-white/20 hover:bg-white/15'
                }`}
                onClick={() => handlePlanSelect(tier.id)}
                whileHover={{ scale: 1.05, y: -2 }}
                whileTap={{ scale: 0.95 }}
              >
                {tier.buttonText}
              </motion.button>
            </motion.div>
          ))}
        </motion.div>

        {/* FAQ Section */}
        <motion.div 
          className="max-w-5xl mx-auto"
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.6 }}
        >
          <h2 className="text-center text-4xl font-bold mb-12 text-white">
            Frequently Asked Questions
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
            <div className="bg-white/5 border border-white/10 rounded-2xl p-8 backdrop-blur-sm transition-all hover:bg-white/8 hover:-translate-y-1">
              <h4 className="text-xl font-semibold mb-4 text-white">Can I change my plan anytime?</h4>
              <p className="text-muted-foreground leading-relaxed">
                Yes, you can upgrade or downgrade your plan at any time. Changes will be reflected in your next billing cycle.
              </p>
            </div>
            <div className="bg-white/5 border border-white/10 rounded-2xl p-8 backdrop-blur-sm transition-all hover:bg-white/8 hover:-translate-y-1">
              <h4 className="text-xl font-semibold mb-4 text-white">Is there a free trial?</h4>
              <p className="text-muted-foreground leading-relaxed">
                Yes, all paid plans come with a 7-day free trial. No credit card required to start.
              </p>
            </div>
            <div className="bg-white/5 border border-white/10 rounded-2xl p-8 backdrop-blur-sm transition-all hover:bg-white/8 hover:-translate-y-1">
              <h4 className="text-xl font-semibold mb-4 text-white">What payment methods do you accept?</h4>
              <p className="text-muted-foreground leading-relaxed">
                We accept all major credit cards, PayPal, and cryptocurrency payments.
              </p>
            </div>
            <div className="bg-white/5 border border-white/10 rounded-2xl p-8 backdrop-blur-sm transition-all hover:bg-white/8 hover:-translate-y-1">
              <h4 className="text-xl font-semibold mb-4 text-white">Can I cancel anytime?</h4>
              <p className="text-muted-foreground leading-relaxed">
                Absolutely! You can cancel your subscription at any time with no cancellation fees.
              </p>
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
};

export default Pricing; 