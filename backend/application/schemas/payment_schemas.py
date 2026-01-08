"""
支付相关的 Pydantic Schema
用于 API 请求/响应验证
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any
from datetime import datetime
from decimal import Decimal


# ============================================================================
# Plan Schemas
# ============================================================================
class PlanBase(BaseModel):
    """套餐基础 Schema"""
    plan_key: str
    tier: str
    billing_cycle: str
    price_cents: int = Field(ge=0)
    currency: str = 'USD'
    news_analysis_limit: int = -1
    social_analysis_limit: int = -1
    data_access: str = 'basic'
    sentiment_analysis: str = 'none'
    api_access: bool = False
    priority_support: bool = False
    duration_days: Optional[int] = None
    description: Optional[str] = None


class PlanResponse(PlanBase):
    """套餐响应 Schema"""
    is_visible: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# Subscription Schemas
# ============================================================================
class SubscriptionBase(BaseModel):
    """订阅基础 Schema"""
    user_id: int
    plan_key: str
    status: str
    auto_renew: bool = False
    provider: Optional[str] = None


class SubscriptionCreate(BaseModel):
    """创建订阅请求 Schema"""
    plan_key: str
    payment_method_id: Optional[str] = None  # Stripe Payment Method ID


class SubscriptionResponse(BaseModel):
    """订阅响应 Schema"""
    subscription_id: int
    user_id: int
    plan_key: str
    status: str
    start_at: datetime
    end_at: Optional[datetime]
    auto_renew: bool
    provider: Optional[str]
    provider_ref: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# Stripe Transaction Schemas
# ============================================================================
class StripeTransactionCreate(BaseModel):
    """创建 Stripe 交易请求 Schema"""
    user_id: int
    plan_key: str
    amount_cents: int = Field(ge=0)
    currency: str = 'USD'
    payment_method_type: Optional[str] = None


class StripeTransactionResponse(BaseModel):
    """Stripe 交易响应 Schema"""
    id: int
    user_id: int
    subscription_id: Optional[int]
    plan_key: str
    stripe_payment_intent_id: Optional[str]
    stripe_charge_id: Optional[str]
    stripe_invoice_id: Optional[str]
    amount_cents: int
    currency: str
    status: str
    payment_method_type: Optional[str]
    card_brand: Optional[str]
    card_last4: Optional[str]
    card_exp_month: Optional[int]
    card_exp_year: Optional[int]
    receipt_url: Optional[str]
    error_code: Optional[str]
    error_message: Optional[str]
    metadata: Optional[Dict[str, Any]]
    paid_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# Stripe Checkout Schemas
# ============================================================================
class CreateCheckoutSessionRequest(BaseModel):
    """创建 Stripe Checkout 会话请求"""
    plan_key: str
    success_url: str
    cancel_url: str
    customer_email: Optional[str] = None


class CreateCheckoutSessionResponse(BaseModel):
    """创建 Stripe Checkout 会话响应"""
    session_id: str
    checkout_url: str
    expires_at: int


# ============================================================================
# Webhook Schemas
# ============================================================================
class WebhookEventResponse(BaseModel):
    """Webhook 事件响应 Schema"""
    event_id: str
    event_type: str
    processed: bool
    processed_at: Optional[datetime]
    error_message: Optional[str]
    retry_count: int
    received_at: datetime

    class Config:
        from_attributes = True