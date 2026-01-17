"""
Stripe 核心业务逻辑服务
处理所有与 Stripe 相关的业务操作
"""

import stripe
from sqlalchemy.orm import Session
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta

from backend.database.models.payment_models import (
    Plan, Subscription, StripeTransaction, StripeWebhookEvent
)
from backend.infrastructure.config.stripe_config import StripeConfig
from backend.utils.stripe_helpers import (
    format_amount_for_stripe,
    extract_card_info,
    extract_billing_details,
    get_stripe_error_info
)

# 初始化 Stripe
stripe.api_key = StripeConfig.SECRET_KEY


class StripeService:
    """Stripe 支付服务"""
    
    def __init__(self, db: Session):
        self.db = db
    
    # ========================================================================
    # Checkout Session 相关
    # ========================================================================
    
    def create_checkout_session(
        self,
        user_id: int,
        plan_key: str,
        success_url: str,
        cancel_url: str,
        customer_email: Optional[str] = None,
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        创建 Stripe Checkout 支付会话
        
        Args:
            user_id: 用户 ID
            plan_key: 套餐标识
            success_url: 支付成功跳转 URL
            cancel_url: 支付取消跳转 URL
            customer_email: 客户邮箱（可选）
            metadata: 额外元数据（可选）
        
        Returns:
            包含 session_id 和 checkout_url 的字典
        """
        try:
            # 1. 查询套餐信息
            plan = self.db.query(Plan).filter_by(plan_key=plan_key).first()
            if not plan or not plan.is_active:
                raise ValueError(f"Plan '{plan_key}' not found or inactive")
            
            # 2. 获取 Stripe Price ID
            stripe_price_id = StripeConfig.get_price_id(plan_key)
            
            # 3. 构建元数据
            session_metadata = {
                'user_id': str(user_id),
                'plan_key': plan_key,
            }
            if metadata:
                session_metadata.update(metadata)
            
            # 4. 创建 Stripe Checkout Session
            session = stripe.checkout.Session.create(
                payment_method_types=['card'],
                line_items=[{
                    'price': stripe_price_id,
                    'quantity': 1
                }],
                mode='subscription' if plan.billing_cycle != 'none' else 'payment',
                success_url=success_url + '?session_id={CHECKOUT_SESSION_ID}',
                cancel_url=cancel_url,
                client_reference_id=str(user_id),
                customer_email=customer_email,
                metadata=session_metadata,
                allow_promotion_codes=True,  # 允许优惠码
                billing_address_collection='auto',  # 自动收集账单地址
            )
            
            return {
                'success': True,
                'session_id': session.id,
                'checkout_url': session.url,
                'expires_at': session.expires_at
            }
            
        except stripe.error.StripeError as e:
            error_info = get_stripe_error_info(e)
            return {
                'success': False,
                'error': error_info
            }
        except Exception as e:
            return {
                'success': False,
                'error': {
                    'error_message': str(e),
                    'error_type': 'InternalError'
                }
            }
    
    def retrieve_checkout_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        检索 Checkout Session 详情
        
        Args:
            session_id: Stripe Session ID
        
        Returns:
            Session 详情字典
        """
        try:
            session = stripe.checkout.Session.retrieve(
                session_id,
                expand=['payment_intent', 'subscription', 'customer']
            )
            
            return {
                'session_id': session.id,
                'payment_status': session.payment_status,
                'payment_intent_id': session.payment_intent.id if session.payment_intent else None,
                'subscription_id': session.subscription.id if session.subscription else None,
                'customer_id': session.customer.id if session.customer else None,
                'customer_email': session.customer_details.email if session.customer_details else None,
                'amount_total': session.amount_total,
                'currency': session.currency,
                'metadata': session.metadata
            }
            
        except stripe.error.StripeError as e:
            print(f"Error retrieving session: {e}")
            return None
    
    # ========================================================================
    # Transaction 相关
    # ========================================================================
    
    def create_transaction_record(
        self,
        user_id: int,
        plan_key: str,
        stripe_payment_intent_id: str,
        amount_cents: int,
        currency: str = 'USD',
        subscription_id: Optional[int] = None,
        metadata: Optional[Dict] = None
    ) -> StripeTransaction:
        """
        创建交易记录
        
        Args:
            user_id: 用户 ID
            plan_key: 套餐标识
            stripe_payment_intent_id: Stripe Payment Intent ID
            amount_cents: 金额(分)
            currency: 货币代码
            subscription_id: 订阅 ID（可选）
            metadata: 额外元数据（可选）
        
        Returns:
            StripeTransaction 对象
        """
        transaction = StripeTransaction(
            user_id=user_id,
            plan_key=plan_key,
            subscription_id=subscription_id,
            stripe_payment_intent_id=stripe_payment_intent_id,
            amount_cents=amount_cents,
            currency=currency.upper(),
            status='created',
            metadata=metadata,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        self.db.add(transaction)
        self.db.commit()
        self.db.refresh(transaction)
        
        return transaction
    
    def update_transaction_from_payment_intent(
        self,
        payment_intent: stripe.PaymentIntent
    ) -> Optional[StripeTransaction]:
        """
        根据 Stripe Payment Intent 更新交易记录
        
        Args:
            payment_intent: Stripe PaymentIntent 对象
        
        Returns:
            更新后的 StripeTransaction 对象
        """
        transaction = self.db.query(StripeTransaction).filter_by(
            stripe_payment_intent_id=payment_intent.id
        ).first()
        
        if not transaction:
            print(f"Transaction not found for payment_intent: {payment_intent.id}")
            return None
        
        # 更新基础状态
        transaction.status = self._map_stripe_status(payment_intent.status)
        transaction.currency = payment_intent.currency.upper()
        transaction.amount_cents = payment_intent.amount
        
        # 提取 Charge 信息
        if payment_intent.charges and payment_intent.charges.data:
            charge = payment_intent.charges.data[0]
            transaction.stripe_charge_id = charge.id
            transaction.receipt_url = charge.receipt_url
            
            # 提取支付方式信息
            if charge.payment_method_details:
                payment_method_details = charge.payment_method_details
                transaction.payment_method_type = payment_method_details.type
                
                # 提取卡信息
                if payment_method_details.card:
                    card = payment_method_details.card
                    transaction.card_brand = card.brand
                    transaction.card_last4 = card.last4
                    transaction.card_exp_month = card.exp_month
                    transaction.card_exp_year = card.exp_year
        
        # 如果支付成功，记录支付时间
        if payment_intent.status == 'succeeded':
            transaction.paid_at = datetime.utcnow()
        
        # 如果支付失败，记录错误信息
        if payment_intent.last_payment_error:
            error = payment_intent.last_payment_error
            transaction.error_code = error.code
            transaction.error_message = error.message
        
        transaction.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(transaction)
        
        return transaction
    
    def get_transaction_by_payment_intent(
        self,
        payment_intent_id: str
    ) -> Optional[StripeTransaction]:
        """根据 Payment Intent ID 查询交易"""
        return self.db.query(StripeTransaction).filter_by(
            stripe_payment_intent_id=payment_intent_id
        ).first()
    
    def get_user_transactions(
        self,
        user_id: int,
        limit: int = 10,
        status: Optional[str] = None
    ) -> List[StripeTransaction]:
        """
        查询用户的交易记录
        
        Args:
            user_id: 用户 ID
            limit: 返回记录数量
            status: 交易状态过滤（可选）
        
        Returns:
            StripeTransaction 列表
        """
        query = self.db.query(StripeTransaction).filter_by(user_id=user_id)
        
        if status:
            query = query.filter_by(status=status)
        
        return query.order_by(
            StripeTransaction.created_at.desc()
        ).limit(limit).all()
    
    # ========================================================================
    # Subscription 相关
    # ========================================================================
    
    def create_subscription_record(
        self,
        user_id: int,
        plan_key: str,
        stripe_subscription_id: str,
        stripe_customer_id: str,
        current_period_end: datetime
    ) -> Subscription:
        """
        创建订阅记录
        
        Args:
            user_id: 用户 ID
            plan_key: 套餐标识
            stripe_subscription_id: Stripe Subscription ID
            stripe_customer_id: Stripe Customer ID
            current_period_end: 当前计费周期结束时间
        
        Returns:
            Subscription 对象
        """
        subscription = Subscription(
            user_id=user_id,
            plan_key=plan_key,
            status='active',
            start_at=datetime.utcnow(),
            end_at=current_period_end,
            auto_renew=True,
            provider='stripe',
            provider_ref=stripe_subscription_id,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        self.db.add(subscription)
        self.db.commit()
        self.db.refresh(subscription)
        
        return subscription
    
    def update_subscription_from_stripe(
        self,
        stripe_subscription: stripe.Subscription
    ) -> Optional[Subscription]:
        """
        根据 Stripe Subscription 更新订阅记录
        
        Args:
            stripe_subscription: Stripe Subscription 对象
        
        Returns:
            更新后的 Subscription 对象
        """
        subscription = self.db.query(Subscription).filter_by(
            provider='stripe',
            provider_ref=stripe_subscription.id
        ).first()
        
        if not subscription:
            print(f"Subscription not found: {stripe_subscription.id}")
            return None
        
        # 更新状态
        subscription.status = self._map_subscription_status(stripe_subscription.status)
        subscription.end_at = datetime.fromtimestamp(stripe_subscription.current_period_end)
        subscription.auto_renew = not stripe_subscription.cancel_at_period_end
        subscription.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(subscription)
        
        return subscription
    
    def cancel_subscription(
        self,
        subscription_id: int,
        cancel_at_period_end: bool = True
    ) -> Dict[str, Any]:
        """
        取消订阅
        
        Args:
            subscription_id: 数据库中的订阅 ID
            cancel_at_period_end: 是否在周期结束时取消
        
        Returns:
            操作结果字典
        """
        try:
            subscription = self.db.query(Subscription).filter_by(
                subscription_id=subscription_id
            ).first()
            
            if not subscription:
                return {'success': False, 'error': 'Subscription not found'}
            
            if subscription.provider != 'stripe':
                return {'success': False, 'error': 'Not a Stripe subscription'}
            
            # 调用 Stripe API 取消订阅
            stripe_subscription = stripe.Subscription.modify(
                subscription.provider_ref,
                cancel_at_period_end=cancel_at_period_end
            )
            
            # 更新数据库
            if cancel_at_period_end:
                subscription.auto_renew = False
            else:
                subscription.status = 'cancelled'
            
            subscription.updated_at = datetime.utcnow()
            self.db.commit()
            
            return {
                'success': True,
                'subscription_id': subscription_id,
                'cancel_at_period_end': cancel_at_period_end
            }
            
        except stripe.error.StripeError as e:
            return {
                'success': False,
                'error': get_stripe_error_info(e)
            }
    
    # ========================================================================
    # Customer 相关
    # ========================================================================
    
    def create_or_get_customer(
        self,
        user_id: int,
        email: str,
        name: Optional[str] = None
    ) -> str:
        """
        创建或获取 Stripe Customer
        
        Args:
            user_id: 用户 ID
            email: 邮箱
            name: 姓名（可选）
        
        Returns:
            Stripe Customer ID
        """
        try:
            # 查询是否已有 Customer
            existing_subscription = self.db.query(Subscription).filter_by(
                user_id=user_id,
                provider='stripe'
            ).first()
            
            if existing_subscription and existing_subscription.provider_ref:
                # 尝试获取已有的 Customer ID
                try:
                    stripe_subscription = stripe.Subscription.retrieve(
                        existing_subscription.provider_ref
                    )
                    return stripe_subscription.customer
                except:
                    pass
            
            # 创建新 Customer
            customer = stripe.Customer.create(
                email=email,
                name=name,
                metadata={'user_id': str(user_id)}
            )
            
            return customer.id
            
        except stripe.error.StripeError as e:
            print(f"Error creating customer: {e}")
            raise
    
    # ========================================================================
    # 辅助方法
    # ========================================================================
    
    def _map_stripe_status(self, stripe_status: str) -> str:
        """
        映射 Stripe 状态到数据库状态
        
        Stripe 状态: requires_payment_method, requires_confirmation, 
                     requires_action, processing, requires_capture, 
                     canceled, succeeded
        
        数据库状态: created, succeeded, pending, failed, refunded, canceled
        """
        status_mapping = {
            'requires_payment_method': 'created',
            'requires_confirmation': 'created',
            'requires_action': 'pending',
            'processing': 'pending',
            'requires_capture': 'pending',
            'canceled': 'canceled',
            'succeeded': 'succeeded'
        }
        
        return status_mapping.get(stripe_status, stripe_status)
    
    def _map_subscription_status(self, stripe_status: str) -> str:
        """
        映射 Stripe 订阅状态到数据库状态
        
        Stripe 状态: incomplete, incomplete_expired, trialing, active, 
                     past_due, canceled, unpaid, paused
        
        数据库状态: active, expired, cancelled, pending, past_due
        """
        status_mapping = {
            'incomplete': 'pending',
            'incomplete_expired': 'expired',
            'trialing': 'active',
            'active': 'active',
            'past_due': 'past_due',
            'canceled': 'cancelled',
            'unpaid': 'past_due',
            'paused': 'cancelled'
        }
        
        return status_mapping.get(stripe_status, 'pending')