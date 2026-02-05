import React from 'react';
import AppleGooglePayButton from './AppleGooglePayButton';
import PayPalButton from './PayPalButton';

/**
 * 支付方式选择器
 * 用于显示多种支付方式（Apple Pay、Google Pay、PayPal、卡支付）
 */
const PaymentMethodSelector = ({
  amount,
  currency,
  planKey,
  planName,
  onExpressPaymentSuccess,
  onExpressPaymentError,
  children,
  showExpressCheckout = true,
  forceShowExpressCheckout = false
}) => {
  console.log('🎨 PaymentMethodSelector rendered', {
    amount,
    currency,
    planKey,
    showExpressCheckout,
    forceShowExpressCheckout
  });

  return (
    <div className="space-y-6">
      {/* Express Checkout (Apple Pay / Google Pay) */}
      {showExpressCheckout && (
        <div>
          <AppleGooglePayButton
            amount={amount}
            currency={currency}
            planKey={planKey}
            planName={planName}
            onSuccess={onExpressPaymentSuccess}
            onError={onExpressPaymentError}
            forceShow={forceShowExpressCheckout}
          />
        </div>
      )}

      {/* PayPal 支付 */}
      {showExpressCheckout && (
        <div>
          <PayPalButton
            planKey={planKey}
            onSuccess={onExpressPaymentSuccess}
            onError={onExpressPaymentError}
          />
        </div>
      )}

      {/* 分隔线 */}
      {showExpressCheckout && (
        <div className="relative">
          <div className="absolute inset-0 flex items-center">
            <div className="w-full border-t border-gray-300"></div>
          </div>
          <div className="relative flex justify-center text-sm">
            <span className="px-4 bg-white text-gray-500">or pay with card</span>
          </div>
        </div>
      )}

      {/* 传统卡支付 */}
      {children}
    </div>
  );
};

export default PaymentMethodSelector;