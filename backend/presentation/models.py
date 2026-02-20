"""
Pydantic Models for Crypto Analytics Platform API

This module defines all the Pydantic models used for request/response validation
in the FastAPI routes. These models ensure type safety, data validation, and
proper API documentation through OpenAPI schema generation.

The models are organized into categories:
- User Authentication Models (registration, login, logout)
- User Profile Models (user data, preferences)
- Data Request Models (exchange selection)
- Response Models (success/failure responses)
"""

from pydantic import BaseModel, EmailStr  # type: ignore
from typing import Optional, Dict, Any, List
from enum import Enum


class UserRegisterRequest(BaseModel):
    """
    Request model for user registration.

    This model validates the data required to create a new user account.
    All fields are required and validated according to their types.

    Attributes:
        full_name (str): User's full name (first and last name)
        username (str): Unique username for the account
        email (EmailStr): Valid email address (automatically validated by Pydantic)
        password (str): User's password (should be hashed on the backend)
    """

    full_name: str
    username: str
    email: EmailStr
    password: str
    influencer_code: Optional[str] = None

class DisclaimerAcceptRequest(BaseModel):
    session_id: str
    disclaimer_version: str
    country: Optional[str] = "GLOBAL"
    disclaimer_text: str  # frontend sends exact text so backend can hash

class UserLoginRequest(BaseModel):
    """
    Request model for user login authentication.

    This model validates the credentials provided during login.
    Email validation ensures proper email format.

    Attributes:
        email (EmailStr): User's registered email address
        password (str): User's password for authentication
    """

    email: EmailStr
    password: str
    influencer_code: Optional[str] = None


class UserLogoutRequest(BaseModel):
    """
    Request model for user logout (currently unused).

    This model was designed for token-based logout but the current
    implementation uses cookie-based authentication instead.

    Attributes:
        token (str): JWT token to invalidate (deprecated)
    """

    token: str


class UserResponse(BaseModel):
    """
    Response model for user profile data.

    This model represents the user information returned after successful
    authentication. Sensitive data like passwords are excluded.

    Attributes:
        user_id (int): Unique database identifier for the user
        username (str): User's unique username
        email (str): User's email address
        full_name (str): User's full name
        is_active (bool): Whether the user account is active/enabled
    """

    user_id: int
    username: str
    email: str
    full_name: str
    is_active: bool
    user_type: str = "normal"
    influencer_code: Optional[str] = None


class Exchange(str, Enum):
    """
    Enumeration of supported cryptocurrency exchanges.

    This enum defines the available exchanges for fetching cryptocurrency
    price data. Used as a query parameter in price endpoints.

    Values:
        binance: Binance exchange (default)
        coingecko: CoinGecko API
    """

    binance = "Binance"
    coingecko = "Coingecko"


class LogoutResponse(BaseModel):
    """
    Response model for logout confirmation.

    This model provides a standardized response format for logout operations,
    indicating success/failure and providing a message.

    Attributes:
        success (bool): Whether the logout operation was successful
        message (str): Human-readable message about the logout result
    """

    success: bool
    message: str

class GenericResonse(BaseModel):
    """
    Simple success/ failure envelope with message    
    """
    success: bool
    message: str

class UserPreferenceRequest(BaseModel):
    """
    Request model for updating user preferences.

    This model captures the user's responses to the risk assessment questionnaire
    and stores their investment preferences. Used to personalize AI forecasts.

    Attributes:
        answers (Dict[str, Any]): Raw questionnaire responses with question IDs as keys
        scores (Dict[str, Any]): Calculated risk scores for different categories
        completed (bool): Whether the questionnaire was fully completed
        completedAt (str): Timestamp when the questionnaire was completed
    """

    answers: Dict[str, Any]
    scores: Dict[str, Any]
    completed: bool
    completedAt: str


class UserPreferenceResponse(BaseModel):
    """
    Response model for preference update confirmation.

    This model provides feedback when user preferences are successfully
    updated or when errors occur during the update process.

    Attributes:
        success (bool): Whether the preference update was successful
        message (str): Human-readable message about the update result
    """

    success: bool
    message: str


class UserPreferenceGetResponse(BaseModel):
    """
    Response model for retrieving user preferences.

    This model returns the user's stored preferences along with status
    information. Preferences are optional as users may not have completed
    the questionnaire yet.

    Attributes:
        success (bool): Whether the preference retrieval was successful
        message (str): Human-readable message about the retrieval result
        preferences (Optional[Dict[str, Any]]): User's stored preferences if available
    """

    success: bool
    message: str
    preferences: Optional[Dict[str, Any]] = None

class DashboardPreferenceRequest(BaseModel):
    """
    Request model to upsert a user's dashboard-level preferences.
    Mirrors columns in auth.user_dashboard_preferences

    Attributes:
        default_exchange(Exchange): default exchange to use
        default_timeframe (Optional[str]): e.g. '1h', '24h', '7d', '30d'
        layout (Optional[Dict[str, Any]]): JSON layout config (grid positions, sizes, etc.)
    """
    default_exchange: Exchange
    default_timeframe: Optional[str] = None
    layout: Optional[Dict[str, Any]] = None

class DashboardPreferenceResponse(BaseModel):
    """
    Response model after upserting dashboard preferences.
    """
    success: bool
    message: str

class DashboardPreferenceGetResponse(BaseModel):
    """
    Response model for fetching current dashboard preferences.
    """
    success: bool
    message: str
    default_exchange: Optional[Exchange] = None
    default_timeframe: Optional[str] = None
    layout: Optional[Dict[str, Any]] = None

class ComponentPreferenceItem(BaseModel):
    """
    One component preference row corresponding to auth.user_component_preferences.

    Attributes:
        component_key (str): unique key for the UI component (e.g., 'price_chart_btc')
        is_visible (bool): whether the component is shown
        display_order (int): ordering index (lower first)
        params (Optional[Dict[str, Any]]): component-specific configuration
    """
    component_key: str
    is_visible: bool = True
    display_order: int
    params: Optional[Dict[str, Any]] = None


class ComponentPreferenceUpsertRequest(BaseModel):
    """
    Request to upsert a batch of component preferences for the user.
    """
    items: List[ComponentPreferenceItem]


class ComponentPreferenceResponse(BaseModel):
    """
    Response model after upserting component preferences.
    """
    success: bool
    message: str


class ComponentPreferenceGetResponse(BaseModel):
    """
    Response model when fetching component preferences for a user.
    """
    success: bool
    message: str
    items: List[ComponentPreferenceItem] = []