"""
Stripe Webhook 事件处理服务
"""

import stripe
from sqlalchemy.orm import Session
from typing import Dict, Any, Optional
from datetime import datetime

from backend.database.models.payment_models import StripeWebhookEvent
from backend.application.services.stripe_service import StripeService
from backend.infrastructure.config.stripe_config import StripeConfig


class WebhookService:
    """Webhook 事件处理服务"""
    
    def __init__(self, db: Session):
        self.db = db
        self.stripe_service = StripeService(db)
    
    def verify_webhook_signature(
        self,
        payload: bytes,
        signature: str
    ) -> Optional[stripe.Event]:
        """
        验证 Webhook 签名
        
        Args:
            payload: 原始请求体
            signature: Stripe-Signature 头
        
        Returns:
            验证通过返回 Event 对象，否则返回 None
        """
        try:
            event = stripe.Webhook.construct_event(
                payload,
                signature,
                StripeConfig.WEBHOOK_SECRET
            )
            return event
        except ValueError as e:
            print(f"Invalid payload: {e}")
            return None
        except stripe.error.SignatureVerificationError as e:
            print(f"Invalid signature: {e}")
            return None
    
    def log_webhook_event(
        self,
        event: stripe.Event
    ) -> StripeWebhookEvent:
        """
        记录 Webhook 事件
        
        Args:
            event: Stripe Event 对象
        
        Returns:
            StripeWebhookEvent 对象
        """
        webhook_event = StripeWebhookEvent(
            event_id=event.id,
            event_type=event.type,
            event_data=event.to_dict(),
            processed=False,
            retry_count=0,
            received_at=datetime.utcnow(),
            created_at=datetime.utcnow()
        )
        
        self.db.add(webhook_event)
        self.db.commit()
        self.db.refresh(webhook_event)
        
        return webhook_event
    
    def process_webhook_event(
        self,
        event: stripe.Event
    ) -> Dict[str, Any]:
        """
        处理 Webhook 事件
        
        Args:
            event: Stripe Event 对象
        
        Returns:
            处理结果字典
        """
        # 1. 记录事件
        webhook_event = self.log_webhook_event(event)
        
        try:
            # 2. 根据事件类型分发处理
            handler_map = {
                # Payment Intent 事件
                'payment_intent.succeeded': self._handle_payment_intent_succeeded,
                'payment_intent.payment_failed': self._handle_payment_intent_failed,
                'payment_intent.created': self._handle_payment_intent_created,
                
                # Checkout Session 事件
                'checkout.session.completed': self._handle_checkout_session_completed,
                
                # Subscription 事件
                'customer.subscription.created': self._handle_subscription_created,
                'customer.subscription.updated': self._handle_subscription_updated,
                'customer.subscription.deleted': self._handle_subscription_deleted,
                
                # Invoice 事件
                'invoice.paid': self._handle_invoice_paid,
                'invoice.payment_failed': self._handle_invoice_payment_failed,
            }
            
            handler = handler_map.get(event.type)
            
            if handler:
                result = handler(event)
                
                # 标记为已处理
                webhook_event.processed = True
                webhook_event.processed_at = datetime.utcnow()
                self.db.commit()
                
                return result
            else:
                print(f"No handler for event type: {event.type}")
                webhook_event.processed = True
                webhook_event.processed_at = datetime.utcnow()
                webhook_event.error_message = f"No handler for event type: {event.type}"
                self.db.commit()
                
                return {'success': True, 'message': 'Event type not handled'}
        
        except Exception as e:
            # 记录错误
            webhook_event.retry_count += 1
            webhook_event.error_message = str(e)
            self.db.commit()
            
            print(f"Error processing webhook: {e}")
            return {'success': False, 'error': str(e)}
    
    # ========================================================================
    # Payment Intent 事件处理
    # ========================================================================
    
    def _handle_payment_intent_created(self, event: stripe.Event) -> Dict[str, Any]:
        """处理 payment_intent.created 事件"""
        payment_intent = event.data.object
        
        # 创建交易记录
        metadata = payment_intent.get('metadata', {})
        user_id = metadata.get('user_id')
        plan_key = metadata.get('plan_key')
        
        if not user_id or not plan_key:
            return {'success': False, 'error': 'Missing user_id or plan_key in metadata'}
        
        transaction = self.stripe_service.create_transaction_record(
            user_id=int(user_id),
            plan_key=plan_key,
            stripe_payment_intent_id=payment_intent.id,
            amount_cents=payment_intent.amount,
            currency=payment_intent.currency,
            metadata=metadata
        )
        
        return {'success': True, 'transaction_id': transaction.id}
    
    def _handle_payment_intent_succeeded(self, event: stripe.Event) -> Dict[str, Any]:
        """处理 payment_intent.succeeded 事件"""
        payment_intent = event.data.object
        
        # 更新交易记录
        transaction = self.stripe_service.update_transaction_from_payment_intent(
            payment_intent
        )
        
        if not transaction:
            return {'success': False, 'error': 'Transaction not found'}
        
        return {'success': True, 'transaction_id': transaction.id}
    
    def _handle_payment_intent_failed(self, event: stripe.Event) -> Dict[str, Any]:
        """处理 payment_intent.payment_failed 事件"""
        payment_intent = event.data.object
        
        # 更新交易记录
        transaction = self.stripe_service.update_transaction_from_payment_intent(
            payment_intent
        )
        
        if not transaction:
            return {'success': False, 'error': 'Transaction not found'}
        
        return {'success': True, 'transaction_id': transaction.id}
    
    # ========================================================================
    # Checkout Session 事件处理
    # ========================================================================
    
    def _handle_checkout_session_completed(self, event: stripe.Event) -> Dict[str, Any]:
        """处理 checkout.session.completed 事件"""
        session = event.data.object
        
        metadata = session.get('metadata', {})
        user_id = metadata.get('user_id')
        plan_key = metadata.get('plan_key')
        
        if not user_id or not plan_key:
            return {'success': False, 'error': 'Missing metadata'}
        
        # 如果是订阅模式
        if session.mode == 'subscription':
            subscription_id = session.subscription
            customer_id = session.customer
            
            # 获取订阅详情
            stripe_subscription = stripe.Subscription.retrieve(subscription_id)
            
            # 创建订阅记录
            subscription = self.stripe_service.create_subscription_record(
                user_id=int(user_id),
                plan_key=plan_key,
                stripe_subscription_id=subscription_id,
                stripe_customer_id=customer_id,
                current_period_end=datetime.fromtimestamp(
                    stripe_subscription.current_period_end
                )
            )
            
            return {'success': True, 'subscription_id': subscription.subscription_id}
        
        # 如果是一次性支付
        elif session.mode == 'payment':
            payment_intent_id = session.payment_intent
            
            # 获取 Payment Intent 详情
            payment_intent = stripe.PaymentIntent.retrieve(payment_intent_id)
            
            # 更新交易记录
            transaction = self.stripe_service.update_transaction_from_payment_intent(
                payment_intent
            )
            
            return {'success': True, 'transaction_id': transaction.id if transaction else None}
        
        return {'success': True}
    
    # ========================================================================
    # Subscription 事件处理
    # ========================================================================
    
    def _handle_subscription_created(self, event: stripe.Event) -> Dict[str, Any]:
        """处理 customer.subscription.created 事件"""
        subscription = event.data.object
        
        # 创建订阅记录
        metadata = subscription.get('metadata', {})
        user_id = metadata.get('user_id')
        plan_key = metadata.get('plan_key')
        
        if not user_id or not plan_key:
            return {'success': False, 'error': 'Missing metadata'}
        
        db_subscription = self.stripe_service.create_subscription_record(
            user_id=int(user_id),
            plan_key=plan_key,
            stripe_subscription_id=subscription.id,
            stripe_customer_id=subscription.customer,
            current_period_end=datetime.fromtimestamp(subscription.current_period_end)
        )
        
        return {'success': True, 'subscription_id': db_subscription.subscription_id}
    
    def _handle_subscription_updated(self, event: stripe.Event) -> Dict[str, Any]:
        """处理 customer.subscription.updated 事件"""
        subscription = event.data.object
        
        # 更新订阅记录
        db_subscription = self.stripe_service.update_subscription_from_stripe(
            subscription
        )
        
        if not db_subscription:
            return {'success': False, 'error': 'Subscription not found'}
        
        return {'success': True, 'subscription_id': db_subscription.subscription_id}
    
    def _handle_subscription_deleted(self, event: stripe.Event) -> Dict[str, Any]:
        """处理 customer.subscription.deleted 事件"""
        subscription = event.data.object
        
        # 更新订阅状态为已取消
        db_subscription = self.db.query(Subscription).filter_by(
            provider='stripe',
            provider_ref=subscription.id
        ).first()
        
        if db_subscription:
            db_subscription.status = 'cancelled'
            db_subscription.updated_at = datetime.utcnow()
            self.db.commit()
            
            return {'success': True, 'subscription_id': db_subscription.subscription_id}
        
        return {'success': False, 'error': 'Subscription not found'}
    
    # ========================================================================
    # Invoice 事件处理
    # ========================================================================
    
    def _handle_invoice_paid(self, event: stripe.Event) -> Dict[str, Any]:
        """处理 invoice.paid 事件"""
        invoice = event.data.object
        
        # 记录支付成功
        print(f"Invoice paid: {invoice.id}")
        
        return {'success': True}
    
    def _handle_invoice_payment_failed(self, event: stripe.Event) -> Dict[str, Any]:
        """处理 invoice.payment_failed 事件"""
        invoice = event.data.object
        
        # 处理支付失败
        subscription_id = invoice.subscription
        
        if subscription_id:
            db_subscription = self.db.query(Subscription).filter_by(
                provider='stripe',
                provider_ref=subscription_id
            ).first()
            
            if db_subscription:
                db_subscription.status = 'past_due'
                db_subscription.updated_at = datetime.utcnow()
                self.db.commit()
        
        return {'success': True}