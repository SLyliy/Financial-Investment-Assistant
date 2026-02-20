"""
FastAPI Router for Crypto Analytics Platform

This module contains all the API routes for the crypto analytics platform including:
- User authentication (register, login, logout)
- User management (profile, preferences)
- Data endpoints (prices, news, social)
- AI model endpoints (sentiment analysis, forecasting)

All routes are organized by tags for better API documentation.
"""

from fastapi import APIRouter, HTTPException, Depends, Response, Request, Query, Path  # type: ignore
from database.scripts import user_auth, user_preference, data_request  # type: ignore
from . import models
from dotenv import load_dotenv  # type: ignore
import os
from typing import Optional
import json
import hashlib
import psycopg2
from datetime import datetime


# Initialize the API router
router = APIRouter()

def _get_db_conn():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise RuntimeError("DATABASE_URL not set")
    return psycopg2.connect(db_url)

@router.post("/disclaimer/accept", tags=["Legal"])
async def accept_disclaimer(payload: models.DisclaimerAcceptRequest, request: Request):
    """
    Append-only logging of disclaimer acceptance.
    Logged before account creation; user_id may be null.
    """
    try:
        disclaimer_hash = hashlib.sha256(payload.disclaimer_text.encode("utf-8")).hexdigest()

        # best effort IP extraction
        ip = request.headers.get("x-forwarded-for") or request.client.host

        conn = _get_db_conn()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO disclaimer_acceptances
              (session_id, disclaimer_version, disclaimer_hash, country, accepted, accepted_at, ip_address, user_id)
            VALUES
              (%s, %s, %s, %s, TRUE, NOW(), %s, NULL)
            """,
            (payload.session_id, payload.disclaimer_version, disclaimer_hash, payload.country, ip)
        )
        conn.commit()
        cur.close()
        conn.close()

        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))



@router.get("/health", tags=["Server Health"])
def health_check():
    """
    Health check endpoint to verify server is running.

    Returns:
        dict: Simple message confirming server status
    """
    return {"message": "server is running!"}


@router.post("/register", tags=["Users"])
async def register(user_data: models.UserRegisterRequest, response: Response):
    """
    Register a new user in the system.

    This endpoint handles user registration by:
    1. Validating the provided user data
    2. Creating a new user account
    3. Generating a JWT access token
    4. Setting the token as an HTTP-only cookie
    5. Returning user details

    Args:
        user_data (models.UserRegisterRequest): User registration data including
            full_name, username, email, and password
        response (Response): FastAPI response object for setting cookies

    Returns:
        dict: Registration result with success status, message, access token, and user details

    Raises:
        HTTPException: 400 if registration fails, 500 for server errors
    """
    try:
        # Debug: Print received data for troubleshooting
        print(f"Received registration data: {user_data}")

        # Attempt to create new user account
        result = user_auth.user_signup(
            full_name=user_data.full_name,
            username=user_data.username,
            email=user_data.email,
            password=user_data.password,
            influencer_code=user_data.influencer_code,
        )

        if result["success"]:
            # Set JWT token as HTTP-only cookie for secure authentication
            response.set_cookie(
                key="access_token",
                value=result["access_token"],
                httponly=True,  # Prevents XSS attacks
                secure=False,  # Set to True in production with HTTPS
                samesite="lax",  # CSRF protection
                max_age=1800,  # Token expires in 30 minutes (1800 seconds)
            )

            # Retrieve user details using the generated access token
            print(result["access_token"])
            user_details_result = user_auth.get_user_details(result["access_token"])

            if user_details_result["success"]:
                user_data = user_details_result["user"]

                # Create user response object with sanitized data
                user_response = models.UserResponse(
                    user_id=user_data["user_id"],
                    username=user_data["username"],
                    email=user_data["email"],
                    full_name=user_data["full_name"],
                    is_active=user_data["is_active"],
                    user_type=user_data.get("user_type", "normal"),
                    influencer_code=user_data.get("influencer_code"),
                )

                return {
                    "success": True,
                    "message": result["message"],
                    "access_token": result["access_token"],
                    "user": user_response,
                }
            else:
                raise HTTPException(
                    status_code=500,
                    detail="Failed to get user details after registration",
                )
        else:
            raise HTTPException(status_code=400, detail=result["message"])

    except HTTPException:
        # Re-raise HTTP exceptions (like the 400 error above) without modification
        raise
    except Exception as e:
        print(f"Registration error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/login", tags=["Users"])
async def login(user_data: models.UserLoginRequest, response: Response):
    """
    Authenticate user with email and password.

    This endpoint handles user login by:
    1. Validating user credentials
    2. Generating a new JWT access token
    3. Setting the token as an HTTP-only cookie
    4. Returning user details

    Args:
        user_data (models.UserLoginRequest): Login credentials (email and password)
        response (Response): FastAPI response object for setting cookies

    Returns:
        dict: Login result with success status, message, access token, and user details

    Raises:
        HTTPException: 401 for invalid credentials, 500 for server errors
    """
    print(f"Login attempt for email: {user_data.email}")
    try:
        # Attempt to authenticate user
        result = user_auth.user_login(
            email=user_data.email,
            password=user_data.password,
            influencer_code=user_data.influencer_code,
        )

        print(f"Login result: {result}")

        if result["success"]:
            # Set JWT token as HTTP-only cookie for secure authentication
            response.set_cookie(
                key="access_token",
                value=result["access_token"],
                httponly=True,  # Prevents XSS attacks
                secure=False,  # Set to True in production with HTTPS
                samesite="lax",  # CSRF protection
                max_age=1800,  # Token expires in 30 minutes (1800 seconds)
            )

            # Retrieve user details using the access token
            user_details_result = user_auth.get_user_details(result["access_token"])

            if user_details_result["success"]:
                user_data = user_details_result["user"]

                # Create user response object with sanitized data
                user_response = models.UserResponse(
                    user_id=user_data["user_id"],
                    username=user_data["username"],
                    email=user_data["email"],
                    full_name=user_data["full_name"],
                    is_active=user_data["is_active"],
                    user_type=user_data.get("user_type", "normal"),
                    influencer_code=user_data.get("influencer_code"),
                )

                return {
                    "success": True,
                    "message": result["message"],
                    "access_token": result["access_token"],
                    "user": user_response,
                }
            else:
                raise HTTPException(
                    status_code=500, detail="Failed to get user details after login"
                )
        else:
            print(f"Login failed: {result['message']}")
            raise HTTPException(status_code=401, detail=result["message"])

    except HTTPException:
        # Re-raise HTTP exceptions (like the 401 error above) without modification
        raise
    except Exception as e:
        print(f"Login error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/logout", tags=["Users"], response_model=models.LogoutResponse)
async def logout(response: Response):
    """
    Logout user by clearing the authentication cookie.

    This endpoint securely logs out the user by:
    1. Deleting the HTTP-only cookie containing the JWT token
    2. Ensuring the same cookie parameters are used for deletion

    Args:
        response (Response): FastAPI response object for cookie manipulation

    Returns:
        models.LogoutResponse: Confirmation of successful logout

    Raises:
        HTTPException: 500 for server errors
    """
    try:
        # Clear the JWT cookie by setting it with the same parameters but deleting it
        response.delete_cookie(
            key="access_token",
            httponly=True,
            secure=False,  # Set to True in production with HTTPS
            samesite="lax",
        )

        return models.LogoutResponse(success=True, message="Logout successful")

    except Exception as e:
        print(f"Logout error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users/{username}", tags=["Users"], response_model=models.UserResponse)
async def get_current_user(
    username: str, current_user: dict = Depends(user_auth.get_current_user_from_cookie)
):
    """
    Get current user information from authentication cookie.

    This is a protected route that requires valid authentication.
    It verifies that the requested username matches the authenticated user
    to prevent unauthorized access to other users' data.

    Args:
        username (str): Username to retrieve (must match authenticated user)
        current_user (dict): Authenticated user data from cookie dependency

    Returns:
        models.UserResponse: User profile information

    Raises:
        HTTPException: 403 for username mismatch, 500 for server errors
    """
    try:
        # Security check: Ensure username matches the authenticated user
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")

        return models.UserResponse(
            user_id=current_user["user_id"],
            username=current_user["username"],
            email=current_user["email"],
            full_name=current_user["full_name"],
            is_active=current_user["is_active"],
            user_type=current_user.get("user_type", "normal"),
            influencer_code=current_user.get("influencer_code"),
        )
    except HTTPException:
        raise
    except Exception as e:
        print(f"Get user error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/users/{username}/preference",
    tags=["Users"],
    response_model=models.UserPreferenceResponse,
)
async def update_user_preference(
    username: str,
    preference_data: models.UserPreferenceRequest,
    current_user: dict = Depends(user_auth.get_current_user_from_cookie),
    request: Request = None,
):
    """
    Update user preferences based on questionnaire answers.

    This is a protected route that allows users to update their preferences
    based on their responses to the risk assessment questionnaire.

    Args:
        username (str): Username for preference update (must match authenticated user)
        preference_data (models.UserPreferenceRequest): User preference data
        current_user (dict): Authenticated user data from cookie dependency
        request (Request): FastAPI request object for accessing cookies

    Returns:
        models.UserPreferenceResponse: Confirmation of preference update

    Raises:
        HTTPException: 403 for username mismatch, 401 for missing token, 400 for update failure, 500 for server errors
    """
    try:
        # Security check: Ensure username matches the authenticated user
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")

        # Convert preference data to JSON string for storage
        selected_preference = json.dumps(preference_data.dict())

        # Extract access token from request cookies
        access_token = request.cookies.get("access_token")
        if not access_token:
            raise HTTPException(status_code=401, detail="No access token found")

        # Update user preferences in the database
        result = user_preference.update_user_preference(
            access_token, selected_preference
        )

        if result["success"]:
            return models.UserPreferenceResponse(
                success=True, message=result["message"]
            )
        else:
            raise HTTPException(status_code=400, detail=result["message"])

    except HTTPException:
        raise
    except Exception as e:
        print(f"Update user preference error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/users/{username}/preference",
    tags=["Users"],
    response_model=models.UserPreferenceGetResponse,
)
async def get_user_preference(
    username: str,
    current_user: dict = Depends(user_auth.get_current_user_from_cookie),
    request: Request = None,
):
    """
    Retrieve user preferences.

    This is a protected route that returns the user's stored preferences
    from their questionnaire responses.

    Args:
        username (str): Username to retrieve preferences for (must match authenticated user)
        current_user (dict): Authenticated user data from cookie dependency
        request (Request): FastAPI request object for accessing cookies

    Returns:
        models.UserPreferenceGetResponse: User preferences data

    Raises:
        HTTPException: 403 for username mismatch, 401 for missing token, 404 for no preferences found, 500 for server errors
    """
    try:
        # Security check: Ensure username matches the authenticated user
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")

        # Extract access token from request cookies
        access_token = request.cookies.get("access_token")
        if not access_token:
            raise HTTPException(status_code=401, detail="No access token found")

        # Retrieve user preferences from the database
        result = user_preference.get_user_preferences(access_token)

        if result["success"]:
            prefs = result.get("preferences")
            if isinstance(prefs, str):
                try:
                    prefs = json.loads(prefs)
                except Exception:
                    prefs = {}
            return models.UserPreferenceGetResponse(
                success=True,
                message=result["message"],
                preferences=result.get("preferences"),
            )
        else:
            raise HTTPException(status_code=404, detail=result["message"])

    except HTTPException:
        raise
    except Exception as e:
        print(f"Get user preference error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get(
    "/users/{username}/preference-assets",
    tags=["Users"],
)
async def get_user_preference_assets(
    username: str,
    current_user: dict = Depends(user_auth.get_current_user_from_cookie),
    request: Request = None,
):
    """
    Get user's selected preference assets (crypto, stocks, forex, futures).
    """
    try:
        # Security check: Ensure username matches the authenticated user
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")

        # Extract access token from request cookies
        access_token = request.cookies.get("access_token")
        if not access_token:
            raise HTTPException(status_code=401, detail="No access token found")

        # Get user ID from token
        user_id = user_auth.get_user_id_from_token(access_token)
        
        # Query user's preference assets
        import psycopg2
        from psycopg2.extras import RealDictCursor
        import os
        
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        query = """
            SELECT 
                c.crypto_id,
                c.name,
                c.symbol_binance as ticker,
                c.category,
                ucp.created_at as selected_at
            FROM auth.user_coin_preferences ucp
            JOIN reference.cryptocurrencies c ON ucp.crypto_id = c.crypto_id
            WHERE ucp.user_id = %s 
            AND ucp.is_active = TRUE
            AND c.is_active = TRUE
            ORDER BY c.category, c.name
        """
        
        cursor.execute(query, (user_id,))
        assets = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return {
            "success": True,
            "count": len(assets),
            "assets": assets
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Get user preference assets error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/users/{username}/dashboard-preference",
    tags=["Users"],
    response_model=models.DashboardPreferenceResponse,
)
async def upsert_dashboard_preference(
    username: str,
    pref: models.DashboardPreferenceRequest,
    current_user: dict = Depends(user_auth.get_current_user_from_cookie),
    request: Request = None,
):
    """
    Upsert dashboard-level preferences (default exchange/timeframe, layout).
    """
    try:
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")

        access_token = request.cookies.get("access_token")
        if not access_token:
            raise HTTPException(status_code=401, detail="No access token found")

        result = user_preference.upsert_dashboard_preference(
            access_token=access_token,
            default_exchange=pref.default_exchange.value,
            default_timeframe=pref.default_timeframe,
            layout=None if pref.layout is None else json.dumps(pref.layout),
        )
        if result["success"]:
            return models.DashboardPreferenceResponse(success=True, message=result["message"])
        raise HTTPException(status_code=400, detail=result["message"])
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/users/{username}/dashboard-preference",
    tags=["Users"],
    response_model=models.DashboardPreferenceGetResponse,
)
async def get_dashboard_preference(
    username: str,
    current_user: dict = Depends(user_auth.get_current_user_from_cookie),
    request: Request = None,
):
    """
    Get dashboard-level preferences for layout & defaults.
    """
    try:
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")

        access_token = request.cookies.get("access_token")
        if not access_token:
            raise HTTPException(status_code=401, detail="No access token found")

        result = user_preference.get_dashboard_preference(access_token)
        if not result["success"]:
            raise HTTPException(status_code=404, detail=result["message"])

        payload = result.get("preference") or {}
        return models.DashboardPreferenceGetResponse(
            success=True,
            message="Dashboard preference loaded",
            default_exchange=(
                models.Exchange(payload["default_exchange"])
                if payload.get("default_exchange")
                else None
            ),
            default_timeframe=payload.get("default_timeframe"),
            layout=payload.get("layout"),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post(
    "/users/{username}/component-preferences",
    tags=["Users"],
    response_model=models.ComponentPreferenceResponse,
)
async def upsert_component_preferences(
    username: str,
    pref_req: models.ComponentPreferenceUpsertRequest,
    current_user: dict = Depends(user_auth.get_current_user_from_cookie),
    request: Request = None,
):
    """
    Upsert visibility/order/params for dashboard components (charts/widgets).
    """
    try:
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")

        access_token = request.cookies.get("access_token")
        if not access_token:
            raise HTTPException(status_code=401, detail="No access token found")

        # Convert items to list of dicts for persistence layer
        items = [i.dict() for i in pref_req.items]
        result = user_preference.upsert_component_preferences(
            access_token=access_token, items=items
        )
        if result["success"]:
            return models.ComponentPreferenceResponse(success=True, message=result["message"])
        raise HTTPException(status_code=400, detail=result["message"])
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/users/{username}/component-preferences",
    tags=["Users"],
    response_model=models.ComponentPreferenceGetResponse,
)
async def get_component_preferences(
    username: str,
    current_user: dict = Depends(user_auth.get_current_user_from_cookie),
    request: Request = None,
):
    """
    Get component-level preferences (for rendering the 8 charts/widgets).
    """
    try:
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")

        access_token = request.cookies.get("access_token")
        if not access_token:
            raise HTTPException(status_code=401, detail="No access token found")

        result = user_preference.get_component_preferences(access_token)
        if not result["success"]:
            raise HTTPException(status_code=404, detail=result["message"])

        items = result.get("items", [])
        # Items already shaped as list[ComponentPreferenceItem]-compatible dicts
        return models.ComponentPreferenceGetResponse(
            success=True,
            message="Component preferences loaded",
            items=[models.ComponentPreferenceItem(**i) for i in items],
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/prices/current", tags=["Current Data"])
def get_current_prices(
    exchange: models.Exchange = Query(
        models.Exchange.binance,
        description="Which exchange to pull prices from",
    )
):
    """
    Get current cryptocurrency prices from specified exchange.

    This endpoint fetches real-time price data for all supported cryptocurrencies
    from the specified exchange (defaults to Binance).

    Args:
        exchange (models.Exchange): Exchange to fetch prices from (default: binance)

    Returns:
        dict: Current price data for all cryptocurrencies

    Raises:
        HTTPException: 404 if no price data available, 500 for server errors
    """
    try:
        result = data_request.get_curr_prices(exchange=exchange.value)
        if result["success"]:
            return result
        else:
            raise HTTPException(status_code=404, detail=result["message"])
    except Exception as e:
        print(f"Error in /prices/current endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/news/current", tags=["Current Data"])
def get_current_news():
    """
    Get current cryptocurrency news.

    This endpoint fetches the latest news articles related to cryptocurrencies
    from various sources including news APIs and social media platforms.

    Returns:
        dict: Current news data for all cryptocurrencies

    Raises:
        HTTPException: 404 if no news data available, 500 for server errors
    """
    try:
        result = data_request.get_curr_news()
        if result["success"]:
            return result
        else:
            raise HTTPException(status_code=404, detail=result["message"])
    except Exception as e:
        print(f"Error in /news/current endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/social/current", tags=["Current Data"])
def get_current_social():
    """
    Get current social media sentiment data.

    This endpoint fetches social media data including Reddit posts, Twitter mentions,
    and other social platform activity related to cryptocurrencies.

    Returns:
        dict: Current social media data for all cryptocurrencies

    Raises:
        HTTPException: 404 if no social data available, 500 for server errors
    """
    try:
        result = data_request.get_curr_social()

        if result["success"]:
            return result
        else:
            raise HTTPException(status_code=404, detail=result["message"])
    except Exception as e:
        print(f"Error in /social/current endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sentiment", tags=["AI Models"])
def get_current_social():
    """
    Get current sentiment analysis for cryptocurrencies.

    This endpoint provides AI-powered sentiment analysis of news articles,
    social media posts, and other text data related to cryptocurrencies.
    The sentiment analysis helps users understand market sentiment trends.

    Returns:
        dict: Sentiment analysis data for all cryptocurrencies

    Raises:
        HTTPException: 404 if no sentiment data available, 500 for server errors
    """
    try:
        result = data_request.get_sentiment()

        if result["success"]:
            return result
        else:
            raise HTTPException(status_code=404, detail=result["message"])
    except Exception as e:
        print(f"Error in /sentiment endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/forecast", tags=["AI Models"])
async def get_forecast(
    user_id: dict = Depends(user_auth.get_current_user_id_from_cookie),
):
    """
    Get cryptocurrency price forecasts for the authenticated user.

    This endpoint provides AI-powered price forecasting based on:
    1. Historical price data
    2. News sentiment analysis
    3. Social media sentiment
    4. User's risk preferences

    The forecast is personalized based on the user's risk tolerance
    and investment preferences from their questionnaire responses.

    Args:
        user_id (dict): Authenticated user ID from cookie dependency

    Returns:
        dict: Personalized forecast data for cryptocurrencies

    Raises:
        HTTPException: 401 for unauthenticated users, 404 if no forecast available, 500 for server errors
    """

    # Verify user authentication
    if not user_id:
        raise HTTPException(status_code=401, detail="Unauthorized: user_id not found")

    try:
        result = data_request.get_forecast(user_id)
        if result["success"]:
            return result
        else:
            raise HTTPException(status_code=404, detail=result["message"])
    except Exception as e:
        print(f"Error in /forecast endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))
