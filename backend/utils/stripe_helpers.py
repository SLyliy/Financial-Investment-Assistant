"""
Stripe 辅助函数
"""

import stripe
from typing import Dict, Any, Optional


def format_amount_for_stripe(amount_cents: int) -> int:
    """
    格式化金额为 Stripe 格式
    
    Args:
        amount_cents: 金额(分)
    
    Returns:
        Stripe 格式的金额
    """
    return amount_cents


def format_amount_from_stripe(stripe_amount: int) -> int:
    """
    从 Stripe 格式转换金额
    
    Args:
        stripe_amount: Stripe 返回的金额
    
    Returns:
        金额(分)
    """
    return stripe_amount


def extract_card_info(payment_method: stripe.PaymentMethod) -> Dict[str, Any]:
    """
    从 Stripe PaymentMethod 提取卡信息
    
    Args:
        payment_method: Stripe PaymentMethod 对象
    
    Returns:
        卡信息字典
    """
    if payment_method.type != 'card':
        return {}
    
    card = payment_method.card
    return {
        'card_brand': card.brand,
        'card_last4': card.last4,
        'card_exp_month': card.exp_month,
        'card_exp_year': card.exp_year,
        'card_country': card.country,
        'card_funding': card.funding
    }


def extract_billing_details(payment_method: stripe.PaymentMethod) -> Dict[str, Any]:
    """
    从 Stripe PaymentMethod 提取账单信息
    
    Args:
        payment_method: Stripe PaymentMethod 对象
    
    Returns:
        账单信息字典
    """
    billing = payment_method.billing_details
    address = billing.address or {}
    
    return {
        'billing_country': address.get('country'),
        'billing_postal_code': address.get('postal_code'),
        'billing_city': address.get('city'),
        'billing_state': address.get('state'),
        'customer_email': billing.email,
        'customer_name': billing.name,
        'customer_phone': billing.phone
    }


def get_stripe_error_info(error: stripe.error.StripeError) -> Dict[str, str]:
    """
    提取 Stripe 错误信息
    
    Args:
        error: Stripe 错误对象
    
    Returns:
        错误信息字典
    """
    return {
        'error_code': error.code if hasattr(error, 'code') else None,
        'error_message': str(error),
        'error_type': type(error).__name__
    }