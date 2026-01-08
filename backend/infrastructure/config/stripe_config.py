"""
Stripe 配置文件
"""

import os
from dotenv import load_dotenv

load_dotenv()


class StripeConfig:
    """Stripe 配置类"""
    
    # Stripe API 密钥
    SECRET_KEY = os.getenv('STRIPE_SECRET_KEY')
    PUBLISHABLE_KEY = os.getenv('STRIPE_PUBLISHABLE_KEY')
    
    # Webhook 密钥
    WEBHOOK_SECRET = os.getenv('STRIPE_WEBHOOK_SECRET')
    
    # API 版本
    API_VERSION = '2023-10-16'
    
    # Price ID 映射 (plan_key -> Stripe Price ID)
    PRICE_MAPPING = {
        'basic_monthly': os.getenv('STRIPE_PRICE_BASIC_MONTHLY'),
        'basic_yearly': os.getenv('STRIPE_PRICE_BASIC_YEARLY'),
        'premium': os.getenv('STRIPE_PRICE_PREMIUM'),
    }
    
    # 货币配置
    DEFAULT_CURRENCY = 'USD'
    
    # 前端URL
    FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:3000')
    
    @classmethod
    def get_price_id(cls, plan_key: str) -> str:
        """根据 plan_key 获取 Stripe Price ID"""
        price_id = cls.PRICE_MAPPING.get(plan_key)
        if not price_id:
            raise ValueError(f"No Stripe Price ID configured for plan: {plan_key}")
        return price_id
    
    @classmethod
    def validate_config(cls):
        """验证配置是否完整"""
        if not cls.SECRET_KEY:
            raise ValueError("STRIPE_SECRET_KEY is not set")
        if not cls.WEBHOOK_SECRET:
            raise ValueError("STRIPE_WEBHOOK_SECRET is not set")
        return True