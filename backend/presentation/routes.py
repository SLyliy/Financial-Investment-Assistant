"""
FastAPI Router for Crypto Analytics Platform

This module contains all the API routes for the crypto analytics platform including:
- User authentication (register, login, logout)
- User management (profile, preferences)
- Data endpoints (prices, news, social)
- AI model endpoints (sentiment analysis, forecasting)

All routes are organized by tags for better API documentation.
"""

from fastapi import APIRouter, HTTPException, Depends, Response, Request, Query, Path, Header, Body # type: ignore
from database.scripts import user_auth, user_preference, data_request  # type: ignore
from application.services import otp_service
from . import models
from dotenv import load_dotenv  # type: ignore
import os
from typing import Optional, Dict, Any
import json
import hashlib
import psycopg2
from datetime import datetime

from jose import jwt
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
try:
    import stripe
except Exception:  # pragma: no cover - allow app boot when stripe isn't installed
    stripe = None
import bcrypt
import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime, timedelta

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

security = HTTPBearer()
if stripe:
    stripe.api_key = os.getenv('STRIPE_SECRET_KEY')


def _ensure_admin(current_user: dict) -> None:
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT role
            FROM auth.users
            WHERE user_id = %s
        """, (current_user.get("user_id"),))
        row = cursor.fetchone()
        if not row or row.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Admin access required")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
# OTP IdP token settings
OTP_IDP_SECRET = os.getenv("OTP_IDP_SECRET", os.getenv("SECRET_KEY", ""))
OTP_IDP_ISSUER = os.getenv("OTP_IDP_ISSUER", "safeguard-otp")
OTP_IDP_AUDIENCE = os.getenv("OTP_IDP_AUDIENCE", "safeguard-app")

async def get_current_user_from_bearer(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    """
    from Bearer Token get user
    """
    try:
        token = credentials.credentials
        
        payload = jwt.decode(
            token, 
            os.getenv("SECRET_KEY"), 
            algorithms=[os.getenv("ALGORITHM", "HS256")]
        )
        
        user_id = int(payload.get("sub"))
        username = payload.get("username")
        email = payload.get("email")
        
        return {
            "user_id": user_id,
            "username": username,
            "email": email
        }
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.JWTError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Token verification failed: {str(e)}")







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
        request_email = user_data.email

        # Require verified email (OTP) before creating account
        if not otp_service.is_verified(user_data.email):
            raise HTTPException(status_code=400, detail="Email not verified. Please verify OTP before registering.")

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
            else:
                raise HTTPException(
                    status_code=500,
                    detail="Failed to get user details after registration",
                )
            otp_service.clear_verified(request_email)
            return {
                "success": True,
                "message": result["message"],
                "access_token": result["access_token"],
                "user": user_response,
            }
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


@router.post("/otp/send", tags=["Users"])
async def send_otp(request_data: models.OtpSendRequest):
    """
    Send OTP to user's email (IdP step).
    """
    try:
        user = user_auth.get_user_by_email(request_data.email)
        if not user:
            raise HTTPException(status_code=404, detail="Email not registered")

        result = otp_service.send_otp(request_data.email)
        if result.get("error") == "smtp_unavailable":
            raise HTTPException(
                status_code=503,
                detail="Email delivery unavailable (SMTP blocked). Use Password Login or enable OTP_DEV_MODE."
            )
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("message", "Failed to send OTP"))
        if result.get("dev_otp"):
            return {"ok": True, "message": result.get("message", "OTP generated (dev mode)."), "dev_otp": result.get("dev_otp")}
        return {"success": True, "message": result.get("message", "OTP sent")}
    except HTTPException:
        raise
    except Exception as e:
        print(f"OTP send error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def _derive_user_id(email: str) -> int:
    import hashlib
    digest = hashlib.sha256(email.lower().encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


@router.post("/otp/send-signup", tags=["Users"])
async def send_signup_otp(request_data: models.OtpSendRequest):
    """
    Send OTP for signup (email must not already be registered).
    """
    try:
        user = user_auth.get_user_by_email(request_data.email)
        if user:
            raise HTTPException(status_code=409, detail="Email already registered")

        result = otp_service.send_otp(request_data.email)
        if result.get("error") == "smtp_unavailable":
            raise HTTPException(
                status_code=503,
                detail="Email delivery unavailable (SMTP blocked). Use Password Login or enable OTP_DEV_MODE."
            )
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("message", "Failed to send OTP"))
        if result.get("dev_otp"):
            return {"ok": True, "message": result.get("message", "OTP generated (dev mode)."), "dev_otp": result.get("dev_otp")}
        return {"success": True, "message": result.get("message", "OTP sent")}
    except HTTPException:
        raise
    except Exception as e:
        print(f"OTP send signup error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/otp/verify-signup", tags=["Users"])
async def verify_signup_otp(request_data: models.OtpVerifyRequest):
    """
    Verify OTP for signup and mark email as verified.
    """
    try:
        result = otp_service.verify_otp(request_data.email, request_data.code)
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("message", "Invalid code"))
        otp_service.mark_verified(request_data.email)
        return {"success": True, "message": "Email verified"}
    except HTTPException:
        raise
    except Exception as e:
        print(f"OTP verify signup error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/otp/verify", tags=["Users"])
async def verify_otp(request_data: models.OtpVerifyRequest):
    """
    Verify OTP and return IdP token.
    """
    try:
        result = otp_service.verify_otp(request_data.email, request_data.code)
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("message", "Invalid code"))

        email = request_data.email
        user = user_auth.get_user_by_email(email)
        if not user:
            raise HTTPException(status_code=404, detail="Email not registered")
        username = user.get("username") or (email.split("@")[0] if email else "user")
        user_id = user.get("user_id")

        payload = {
            "sub": str(user_id),
            "email": email,
            "username": username,
            "iss": OTP_IDP_ISSUER,
            "aud": OTP_IDP_AUDIENCE,
        }

        idp_token = jwt.encode(payload, OTP_IDP_SECRET, algorithm=os.getenv("ALGORITHM", "HS256"))

        return {"success": True, "message": "OTP verified", "idp_token": idp_token}
    except HTTPException:
        raise
    except Exception as e:
        print(f"OTP verify error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/otp/exchange", tags=["Users"], response_model=models.OtpExchangeResponse)
async def exchange_otp_token(request_data: models.OtpExchangeRequest, response: Response):
    """
    Exchange IdP token for app JWT and set session cookie.
    """
    try:
        payload = jwt.decode(
            request_data.idp_token,
            OTP_IDP_SECRET,
            algorithms=[os.getenv("ALGORITHM", "HS256")],
            audience=OTP_IDP_AUDIENCE,
            issuer=OTP_IDP_ISSUER,
        )

        email = payload.get("email")
        user = user_auth.get_user_by_email(email)
        if not user:
            raise HTTPException(status_code=404, detail="Email not registered")

        username = user.get("username")
        user_id = user.get("user_id")

        access_token = user_auth.create_access_token(
            data={"sub": str(user_id), "email": email, "username": username}
        )

        response.set_cookie(
            key="access_token",
            value=access_token,
            httponly=True,
            secure=False,
            samesite="lax",
            max_age=1800,
        )

        user_response = models.UserResponse(
            user_id=int(user_id),
            username=username,
            email=email,
            full_name=user.get("full_name"),
            is_active=user.get("is_active", True),
        )

        return {
            "success": True,
            "message": "OTP login successful.",
            "access_token": access_token,
            "user": user_response,
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"OTP exchange error: {e}")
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

        # Extract access token from Authorization header or cookies
        access_token = user_auth.get_access_token_from_request(request)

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

        # Extract access token from Authorization header or cookies
        access_token = user_auth.get_access_token_from_request(request)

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

        # Extract access token from Authorization header or cookies
        access_token = user_auth.get_access_token_from_request(request)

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

        access_token = user_auth.get_access_token_from_request(request)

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

        access_token = user_auth.get_access_token_from_request(request)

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






# ============================================================================
# ============================================================================
# Stripe payment related routes (added at the end of file)
# ============================================================================

# Import payment related database operation scripts
from database.scripts import payment_operations  # type: ignore

@router.get("/plans", tags=["Payments"])
async def get_plans():
    """
    Get all available subscription plans
    """
    try:
        import psycopg2
        from psycopg2.extras import RealDictCursor
        
            # Connect to database directly
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        cursor.execute("""
            SELECT 
                plan_id, plan_key, tier, billing_cycle,
                price_cents, currency, description,
                news_analysis_limit, social_analysis_limit,
                data_access, sentiment_analysis,
                api_access, priority_support, duration_days,
                stripe_price_id, stripe_product_id,
                is_active, created_at, updated_at
            FROM payments.plans
            WHERE is_active = TRUE
            ORDER BY price_cents;
        """)
        
        plans = cursor.fetchall()
        cursor.close()
        conn.close()
        
        if not plans:
            return {"success": False, "plans": [], "message": "No plans available"}
        # RealDictCursor already returns dictionary format
        plans_list = []
        for plan in plans:
            plans_list.append({
                "plan_id": plan["plan_id"],
                "plan_key": plan["plan_key"],
                "tier": plan["tier"],
                "billing_cycle": plan["billing_cycle"],
                "price_cents": plan["price_cents"],
                "currency": plan["currency"],
                "description": plan["description"],
                "news_analysis_limit": plan["news_analysis_limit"],
                "social_analysis_limit": plan["social_analysis_limit"],
                "data_access": plan["data_access"],
                "sentiment_analysis": plan["sentiment_analysis"],
                "api_access": plan["api_access"],
                "priority_support": plan["priority_support"],
                "duration_days": plan["duration_days"],
                "stripe_price_id": plan["stripe_price_id"],
                "stripe_product_id": plan["stripe_product_id"],
                "is_active": plan["is_active"],
                "created_at": plan["created_at"].isoformat() if plan["created_at"] else None,
                "updated_at": plan["updated_at"].isoformat() if plan["updated_at"] else None
            })
        
        return {
            "success": True,
            "plans": plans_list
        }
        
    except Exception as e:
        print(f"Error getting plans: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stripe/create-checkout-session", tags=["Payments"])
async def create_checkout_session(
    request_data: models.CreateCheckoutSessionRequest,
    authorization: str = Header(None)
):
    """
    创建 Stripe Checkout Session
    
    需要在 Header 中提供 Bearer Token:
        Authorization: Bearer <your_token>
    """
    try:
       # 1. Verify Bearer Token
        if not authorization:
            raise HTTPException(status_code=401, detail="No access token found")
        
        if not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Invalid authorization header format")
        
        token = authorization.replace("Bearer ", "").strip()
        
        try:
            from jose import jwt
            payload = jwt.decode(token, os.getenv("SECRET_KEY"), algorithms=[os.getenv("ALGORITHM", "HS256")])
            user_id = int(payload.get("sub"))
            user_email = payload.get("email")
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token has expired")
        except jwt.JWTError as e:
            raise HTTPException(status_code=401, detail=f"Invalid token: {str(e)}")
        except Exception as e:
            raise HTTPException(status_code=401, detail=f"Token verification failed: {str(e)}")
        
           # 3. Call payment_operations to create Checkout Session
        from database.scripts import payment_operations
        
        result = payment_operations.create_stripe_checkout_session(
            user_id=user_id,
            plan_key=request_data.plan_key,
            success_url=request_data.success_url,
            cancel_url=request_data.cancel_url,
            customer_email=user_email,
            influencer_code=request_data.influencer_code
        )
        
        if not result.get("success"):
            raise HTTPException(
                status_code=400, 
                detail=result.get("message", "Failed to create checkout session")
            )
        
        return {
            "success": True,
            "session_id": result.get("session_id"),
            "session_url": result.get("session_url")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in create_checkout_session: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stripe/checkout-session/{session_id}", tags=["Payments"])
async def get_checkout_session(
    session_id: str,
    current_user: dict = Depends(get_current_user_from_bearer)  # Using  Bearer
):
    try:
        result = payment_operations.get_checkout_session_details(session_id)
        
        if result["success"]:
            return result
        else:
            raise HTTPException(status_code=404, detail=result["message"])
    
    except Exception as e:
        print(f"Error in /stripe/checkout-session endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stripe/verify-session/{session_id}", tags=["Payments"])
async def verify_checkout_session(
    session_id: str,
    current_user: dict = Depends(get_current_user_from_bearer)  # Using  Bearer
):
    """
    Verify Stripe Checkout session and write transaction/subscription to DB.
    """
    try:
        from database.scripts import payment_operations
        result = payment_operations.record_checkout_session(session_id)
        if result.get("success"):
            return result
        raise HTTPException(status_code=400, detail=result.get("message", "Failed to verify session"))
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in /stripe/verify-session endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))



@router.get("/users/{username}/subscription", tags=["Payments"])
async def get_user_subscription(
    username: str,
    current_user: dict = Depends(get_current_user_from_bearer)  # Using Bearer
):
    try:
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")
        
        user_id = current_user["user_id"]
        result = payment_operations.get_user_active_subscription(user_id)
        
        return result
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in /users/{username}/subscription endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/users/{username}/transactions", tags=["Payments"])
async def get_user_transactions(
    username: str,
    limit: int = Query(10, ge=1, le=100),
    status: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user_from_bearer)  # ← 改为 Bearer
):
    try:
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")
        
        user_id = current_user["user_id"]
        result = payment_operations.get_user_transactions(
            user_id=user_id,
            limit=limit,
            status=status
        )
        
        if result["success"]:
            return result
        else:
            raise HTTPException(status_code=404, detail=result["message"])
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in /users/{username}/transactions endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/users/{username}/subscription/cancel", tags=["Payments"])
async def cancel_user_subscription(
    username: str,
    cancel_request: models.CancelSubscriptionRequest,
    current_user: dict = Depends(get_current_user_from_bearer)  # Using Bearer
):
    try:
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")
        
        user_id = current_user["user_id"]
        result = payment_operations.cancel_user_subscription(
            user_id=user_id,
            cancel_at_period_end=cancel_request.cancel_at_period_end
        )
        
        if result["success"]:
            return result
        else:
            raise HTTPException(status_code=400, detail=result["message"])
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in cancel subscription endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stripe/webhook", tags=["Payments"])
async def stripe_webhook(request: Request):
    """
   Stripe Webhook receiver endpoint
    
    **Important**: This endpoint must be configured in Stripe Dashboard.
    
    **Configuration steps**:
    1. Login to Stripe Dashboard
    2. Go to Developers > Webhooks
    3. Add endpoint URL: https://your-domain.com/stripe/webhook
    4. Select event types
    5. Copy Webhook signing secret to .env
    
    Args:
        request: FastAPI Request object
    
    Returns:
        dict: Webhook processing result
    """
    try:
             # Get raw request body and signature
        payload = await request.body()
        signature = request.headers.get("stripe-signature")
        
        if not signature:
            raise HTTPException(status_code=400, detail="Missing stripe-signature header")
        
           # Process Webhook event
        result = payment_operations.handle_stripe_webhook(
            payload=payload,
            signature=signature
        )
        
       # Always return 200, even if processing fails (to avoid Stripe retries)
        return {"received": True, "event_id": result.get("event_id")}
    
    except Exception as e:
        print(f"Webhook error: {e}")
        # Return 200 to avoid Stripe retries
        return {"received": False, "error": str(e)}


@router.get("/users/{username}/check-subscription-limit", tags=["Payments"])
async def check_subscription_limit(
    username: str,
    limit_type: str = Query(..., description="限制类型"),
    current_user: dict = Depends(get_current_user_from_bearer)  # Using Bearer
):
    try:
        if current_user["username"] != username:
            raise HTTPException(status_code=403, detail="Forbidden: username mismatch")
        
        user_id = current_user["user_id"]
        result = payment_operations.check_user_subscription_limit(
            user_id=user_id,
            limit_type=limit_type
        )
        
        return result
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in check-subscription-limit endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))




@router.post("/stripe/create-payment-intent", tags=["Payments"])
async def create_payment_intent(
    request_data: models.CreatePaymentIntentRequest,
    authorization: str = Header(None)
):
    """
    创建 Payment Intent（用于前端 Stripe Elements）
    
    与 create-checkout-session 的区别：
    - create-checkout-session: 跳转到 Stripe 托管页面
    - create-payment-intent: 在你的网站内嵌入支付表单
    """
    try:
       # 1. Verify Bearer Token
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Invalid authorization")
        
        token = authorization.replace("Bearer ", "").strip()
        
        try:
            from jose import jwt
            payload = jwt.decode(token, os.getenv("SECRET_KEY"), algorithms=[os.getenv("ALGORITHM", "HS256")])
            user_id = int(payload.get("sub"))
            username = payload.get("username")
            user_email = payload.get("email")
        except Exception as e:
            raise HTTPException(status_code=401, detail=f"Token verification failed: {str(e)}")
        
         # 2. Get plan price
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        cursor.execute("""
            SELECT plan_key, tier, billing_cycle, price_cents, currency, duration_days
            FROM payments.plans
            WHERE plan_key = %s AND is_active = TRUE
        """, (request_data.plan_key,))
        
        plan = cursor.fetchone()
        
        if not plan:
            cursor.close()
            conn.close()
            raise HTTPException(status_code=404, detail=f"Plan not found: {request_data.plan_key}")
        
         # 3. Create Stripe Payment Intent
        try:
            metadata = {
                'user_id': user_id,
                'username': username,
                'plan_key': request_data.plan_key,
                'tier': plan['tier'],
                'billing_cycle': plan['billing_cycle']
            }
            if request_data.influencer_code:
                metadata['influencer_code'] = request_data.influencer_code

            payment_intent = stripe.PaymentIntent.create(
                amount=plan['price_cents'],
                currency=request_data.currency.lower(),
                automatic_payment_methods={'enabled': True},
                metadata=metadata,
                description=f"{plan['tier']} - {plan['billing_cycle']} subscription"
            )
            
            print(f"✅ Payment Intent created: {payment_intent.id} for user {username}")
            
             # 4. Record to database
            cursor.execute("""
                INSERT INTO payments.stripe_transactions 
                (user_id, plan_key, amount_cents, currency, 
                 stripe_payment_intent_id, status, payment_method_type, influencer_code)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, (
                user_id,
                request_data.plan_key,
                plan['price_cents'],
                request_data.currency.lower(),
                payment_intent.id,
                'created',
                None,
                request_data.influencer_code
            ))
            
            conn.commit()
            cursor.close()
            conn.close()
            
            return {
                'success': True,
                'client_secret': payment_intent.client_secret,
                'payment_intent_id': payment_intent.id,
                'amount': plan['price_cents'],
                'currency': request_data.currency,
                'plan_key': request_data.plan_key
            }
            
        except stripe.error.StripeError as e:
            cursor.close()
            conn.close()
            print(f"❌ Stripe Error: {str(e)}")
            raise HTTPException(status_code=400, detail=f"Stripe error: {str(e)}")
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error in create_payment_intent: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
        




@router.post("/stripe/confirm-payment", tags=["Payments"])
async def confirm_payment(
    request_data: models.ConfirmPaymentRequest,
    authorization: str = Header(None)
):
    """
    Confirm payment success and activate subscription
    
    ✅ Auto-detect payment method: card / apple_pay / google_pay
    """
    try:
          # 1. Verify Token
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Invalid authorization")
        
        token = authorization.replace("Bearer ", "").strip()
        
        try:
            from jose import jwt
            payload = jwt.decode(token, os.getenv("SECRET_KEY"), algorithms=[os.getenv("ALGORITHM", "HS256")])
            user_id = int(payload.get("sub"))
            username = payload.get("username")
        except Exception as e:
            raise HTTPException(status_code=401, detail=f"Token verification failed: {str(e)}")
         # 2. Retrieve Payment Intent (expand payment_method)
        try:
            payment_intent = stripe.PaymentIntent.retrieve(
                request_data.payment_intent_id,
                expand=['payment_method']  #Expand payment method
            )
        except stripe.error.StripeError as e:
            raise HTTPException(status_code=400, detail=f"Invalid Payment Intent: {str(e)}")
        
        if payment_intent.status != 'succeeded':
            raise HTTPException(
                status_code=400, 
                detail=f"Payment not completed. Status: {payment_intent.status}"
            )
        
              # 3. Detect payment method ✅ New logic
        payment_method_type = 'card'  # Default value
        card_brand = None
        card_last4 = None
        
        if payment_intent.payment_method:
            pm = payment_intent.payment_method
            payment_method_type = pm.type  # 'card' / 'apple_pay' / 'google_pay' / 'link'
            
           # If card payment, extract card information
            if pm.type == 'card' and hasattr(pm, 'card'):
                card_brand = pm.card.brand  # 'visa', 'mastercard', 'amex'
                card_last4 = pm.card.last4
            
            # Apple Pay and Google Pay are essentially tokenized cards
            # Stripe automatically marks them as 'card' type, but can be identified
            if pm.type == 'card' and hasattr(pm.card, 'wallet'):
                wallet_type = pm.card.wallet.type if pm.card.wallet else None
                if wallet_type == 'apple_pay':
                    payment_method_type = 'apple_pay'
                elif wallet_type == 'google_pay':
                    payment_method_type = 'google_pay'
                
                     # Apple Pay / Google Pay don't expose real card numbers
                # But Stripe provides virtual card numbers
                if pm.card.wallet and hasattr(pm.card.wallet, 'dynamic_last4'):
                    card_last4 = pm.card.wallet.dynamic_last4
        
        print(f"✅ Detected payment method: {payment_method_type}")
        if card_brand:
            print(f"   Card: {card_brand} ending in {card_last4}")
        
            # 4. Get plan information from metadata
        plan_key = payment_intent.metadata.get('plan_key')
        if not plan_key:
            raise HTTPException(status_code=400, detail="Missing plan_key in payment metadata")
        
          # 5. Update transaction status (✅ Save payment method)
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
                
        # Update transaction record
        cursor.execute("""
            UPDATE payments.stripe_transactions
            SET status = 'succeeded',
                stripe_charge_id = %s,
                payment_method_type = %s,
                card_brand = %s,
                card_last4 = %s,
                paid_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE stripe_payment_intent_id = %s
            RETURNING id, plan_key, amount_cents, currency
        """, (
            payment_intent.latest_charge,
            payment_method_type,  
            card_brand,          
            card_last4,          
            request_data.payment_intent_id
        ))
        
        transaction = cursor.fetchone()
        
        if not transaction:
            cursor.close()
            conn.close()
            raise HTTPException(status_code=404, detail="Transaction not found")
        
           # 6. Get plan information
        cursor.execute("""
            SELECT tier, billing_cycle, duration_days
            FROM payments.plans
            WHERE plan_key = %s
        """, (transaction['plan_key'],))
        
        plan = cursor.fetchone()
        
            # 7. Create/update subscription
        start_date = datetime.now()
        end_date = start_date + timedelta(days=plan['duration_days'])
        
        cursor.execute("""
            INSERT INTO payments.subscriptions 
            (user_id, plan_key, status, start_at, end_at, 
             provider, provider_ref, auto_renew)
            VALUES (%s, %s, 'active', %s, %s, 'stripe', %s, FALSE)
            ON CONFLICT (user_id) WHERE status = 'active'
            DO UPDATE SET
                plan_key = EXCLUDED.plan_key,
                start_at = EXCLUDED.start_at,
                end_at = EXCLUDED.end_at,
                provider_ref = EXCLUDED.provider_ref,
                updated_at = CURRENT_TIMESTAMP
            RETURNING subscription_id
        """, (
            user_id,
            transaction['plan_key'],
            start_date,
            end_date,
            request_data.payment_intent_id
        ))
        
        subscription = cursor.fetchone()
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"✅ Payment confirmed for user {username}: {request_data.payment_intent_id}")
        print(f"   Payment method: {payment_method_type}")
        
        return {
            'success': True,
            'message': 'Payment confirmed and subscription activated',
            'payment_intent_id': payment_intent.id,
            'subscription_id': subscription['subscription_id'],
            'payment_method': {
                'type': payment_method_type,  # Return payment method
                'card_brand': card_brand,
                'card_last4': card_last4
            },
            'plan': {
                'tier': plan['tier'],
                'billing_cycle': plan['billing_cycle'],
                'end_date': end_date.isoformat()
            },
            'transaction': {
                'id': transaction['id'],
                'amount': transaction['amount_cents'],
                'currency': transaction['currency']
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error in confirm_payment: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# ==========================================================================
# Add new API endpoint to query Apple Pay and Google Pay usage statistics
# ==========================================================================


@router.get("/admin/payment-methods-stats", tags=["Payments"])
async def get_payment_methods_stats(
    current_user: dict = Depends(get_current_user_from_bearer)
):
    """
     Query usage statistics for each payment method
    
    Returns:
    - Transaction count for each payment method
    - Total revenue for each payment method
    - Success rate
    """
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        cursor.execute("""
            SELECT 
                COALESCE(payment_method_type, 'unknown') AS payment_method,
                COUNT(*) AS transaction_count,
                SUM(amount_cents) / 100.0 AS total_revenue_usd,
                COUNT(CASE WHEN status = 'succeeded' THEN 1 END) AS successful_count,
                COUNT(CASE WHEN status = 'failed' THEN 1 END) AS failed_count,
                ROUND(
                    100.0 * COUNT(CASE WHEN status = 'succeeded' THEN 1 END) / COUNT(*),
                    2
                ) AS success_rate
            FROM payments.stripe_transactions
            GROUP BY payment_method_type
            ORDER BY total_revenue_usd DESC
        """)
        
        stats = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return {
            'success': True,
            'stats': stats
        }
        
    except Exception as e:
        print(f"Error getting payment methods stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/paypal/create-order", tags=["Payments"])
async def create_paypal_order(
    request: Request,
    current_user: dict = Depends(get_current_user_from_bearer)
):
    """create PayPal order"""
    try:
        body = await request.json()
        plan_key = body.get("plan_key")
        
        if not plan_key:
            raise HTTPException(status_code=400, detail="plan_key is required")
            
        result = payment_operations.create_paypal_order(
            user_id=current_user["user_id"],
            plan_key=plan_key
        )
        
        if not result["success"]:
            raise HTTPException(status_code=400, detail=result["message"])
            
        return result
        
    except Exception as e:
        print(f"Error creating PayPal order: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/paypal/capture-order", tags=["Payments"])
async def capture_paypal_order(
    request: Request,
    current_user: dict = Depends(get_current_user_from_bearer)
):
    """Capture PayPal order."""
    try:
        body = await request.json()
        order_id = body.get("order_id")
        
        if not order_id:
            raise HTTPException(status_code=400, detail="order_id is required")
            
        result = payment_operations.capture_paypal_order(order_id)
        
        if not result["success"]:
            raise HTTPException(status_code=400, detail=result["message"])
            
        return result
        
    except Exception as e:
        print(f"Error capturing PayPal order: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================================================
# Admin: Users, Influencers, Revenue
# ==========================================================================

@router.get("/admin/users", tags=["Admin"])
async def admin_list_users(
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        try:
            if search:
                cursor.execute("""
                SELECT
                    u.user_id,
                    u.username,
                    u.email,
                    u.full_name,
                    u.is_active,
                    u.role,
                    u.user_type,
                    u.influencer_code,
                    u.created_at,
                    u.last_login_at,
                    u.referral_code_used,
                    u.referred_influencer_id,
                    u.referred_at,
                    i.name AS referred_influencer_name
                FROM auth.users u
                LEFT JOIN marketing.influencers i
                    ON u.referred_influencer_id = i.id
                WHERE u.username ILIKE %s OR u.email ILIKE %s OR u.full_name ILIKE %s
                ORDER BY u.created_at DESC
                LIMIT %s OFFSET %s
                """, (f"%{search}%", f"%{search}%", f"%{search}%", limit, offset))
            else:
                cursor.execute("""
                SELECT
                    u.user_id,
                    u.username,
                    u.email,
                    u.full_name,
                    u.is_active,
                    u.role,
                    u.user_type,
                    u.influencer_code,
                    u.created_at,
                    u.last_login_at,
                    u.referral_code_used,
                    u.referred_influencer_id,
                    u.referred_at,
                    i.name AS referred_influencer_name
                FROM auth.users u
                LEFT JOIN marketing.influencers i
                    ON u.referred_influencer_id = i.id
                ORDER BY u.created_at DESC
                LIMIT %s OFFSET %s
                """, (limit, offset))
        except psycopg2.errors.UndefinedColumn:
            conn.rollback()
            if search:
                cursor.execute("""
                    SELECT user_id, username, email, full_name, is_active, role, user_type, influencer_code, created_at, last_login_at
                    FROM auth.users
                    WHERE username ILIKE %s OR email ILIKE %s OR full_name ILIKE %s
                    ORDER BY created_at DESC
                    LIMIT %s OFFSET %s
                """, (f"%{search}%", f"%{search}%", f"%{search}%", limit, offset))
            else:
                cursor.execute("""
                    SELECT user_id, username, email, full_name, is_active, role, user_type, influencer_code, created_at, last_login_at
                    FROM auth.users
                    ORDER BY created_at DESC
                    LIMIT %s OFFSET %s
                """, (limit, offset))
        users = cursor.fetchall()
        return {"success": True, "users": users}
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.post("/admin/users", tags=["Admin"])
async def admin_create_user(
    payload: Dict[str, Any] = Body(...),
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    required = ["username", "email", "password"]
    missing = [k for k in required if not payload.get(k)]
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing fields: {', '.join(missing)}")
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor()
        hashed_password = bcrypt.hashpw(payload["password"].encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        cursor.execute("""
            INSERT INTO auth.users (username, email, hashed_password, full_name, is_active, role, user_type, influencer_code, last_login_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NULL)
            RETURNING user_id
        """, (
            payload["username"],
            payload["email"],
            hashed_password,
            payload.get("full_name"),
            payload.get("is_active", True),
            # DEV/TEST: enforce admin as default role for newly created users.
            "admin",
            payload.get("user_type", "normal"),
            payload.get("influencer_code")
        ))
        user_id = cursor.fetchone()[0]
        conn.commit()
        return {"success": True, "user_id": user_id}
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
        raise HTTPException(status_code=409, detail="Username or email already exists")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.patch("/admin/users/{user_id}", tags=["Admin"])
async def admin_update_user(
    user_id: int,
    payload: Dict[str, Any] = Body(...),
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    allowed = {
        "username", "email", "full_name", "is_active",
        "role", "user_type", "influencer_code"
    }
    updates = {k: v for k, v in payload.items() if k in allowed}
    new_password = payload.get("new_password")
    if not updates and not new_password:
        raise HTTPException(status_code=400, detail="No valid fields to update")

    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor()
        if updates:
            set_parts = [f"{k} = %s" for k in updates.keys()]
            values = list(updates.values())
            values.append(user_id)
            cursor.execute(f"""
                UPDATE auth.users
                SET {", ".join(set_parts)}, updated_at = NOW()
                WHERE user_id = %s
            """, values)
        if new_password:
            hashed_password = bcrypt.hashpw(new_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
            cursor.execute("""
                UPDATE auth.users
                SET hashed_password = %s, updated_at = NOW()
                WHERE user_id = %s
            """, (hashed_password, user_id))
        conn.commit()
        return {"success": True}
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.delete("/admin/users/{user_id}", tags=["Admin"])
async def admin_delete_user(
    user_id: int,
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor()
        cursor.execute("DELETE FROM auth.users WHERE user_id = %s", (user_id,))
        conn.commit()
        return {"success": True}
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.get("/admin/influencers", tags=["Admin"])
async def admin_list_influencers(
    commission_threshold_cents: int = Query(0, ge=0),
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT
                i.id,
                i.name,
                i.referral_code,
                i.status,
                i.created_at,
                COALESCE(COUNT(t.id) FILTER (WHERE t.status = 'succeeded'), 0) AS usage_count,
                COALESCE(SUM(t.amount_cents) FILTER (WHERE t.status = 'succeeded'), 0) AS total_revenue_cents
            FROM marketing.influencers i
            LEFT JOIN payments.stripe_transactions t
                ON t.influencer_code = i.referral_code
            GROUP BY i.id
            ORDER BY i.created_at DESC
        """)
        influencers = cursor.fetchall()
        for item in influencers:
            total = int(item.get("total_revenue_cents") or 0)
            eligible = max(total - commission_threshold_cents, 0)
            item["eligible_revenue_cents"] = eligible
            item["commission_cents"] = int(round(eligible * 0.30))
        return {"success": True, "influencers": influencers}
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.get("/admin/influencer-codes", tags=["Admin"])
async def admin_list_influencer_codes(
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT to_regclass('marketing.influencer_codes') AS reg")
        has_influencer_codes = bool(cursor.fetchone()["reg"])

        if has_influencer_codes:
            cursor.execute("""
                SELECT
                    ic.id,
                    ic.code,
                    ic.is_active,
                    ic.usage_count,
                    ic.created_at,
                    ic.updated_at,
                    i.id AS influencer_id,
                    i.name AS influencer_name
                FROM marketing.influencer_codes ic
                JOIN marketing.influencers i ON i.id = ic.influencer_id
                ORDER BY ic.created_at DESC
            """)
            codes = cursor.fetchall()
        else:
            # Backward-compatible fallback for DBs without marketing.influencer_codes.
            cursor.execute("""
                SELECT
                    i.id,
                    i.referral_code AS code,
                    (i.status = 'active') AS is_active,
                    COALESCE(COUNT(t.id) FILTER (WHERE t.status = 'succeeded'), 0) AS usage_count,
                    i.created_at,
                    i.created_at AS updated_at,
                    i.id AS influencer_id,
                    i.name AS influencer_name
                FROM marketing.influencers i
                LEFT JOIN payments.stripe_transactions t
                    ON t.influencer_code = i.referral_code
                WHERE i.referral_code IS NOT NULL
                GROUP BY i.id
                ORDER BY i.created_at DESC
            """)
            codes = cursor.fetchall()
        return {"success": True, "codes": codes}
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.get("/admin/influencer-codes/analytics", tags=["Admin"])
async def admin_influencer_codes_analytics(
    range_days: int = Query(30, ge=1, le=365, alias="range"),
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT to_regclass('marketing.influencer_codes') AS reg")
        has_influencer_codes = bool(cursor.fetchone()["reg"])
        cursor.execute("SELECT to_regclass('marketing.referrals') AS reg")
        has_referrals = bool(cursor.fetchone()["reg"])

        if has_influencer_codes:
            cursor.execute("""
                SELECT COUNT(*) AS active_codes
                FROM marketing.influencer_codes
                WHERE is_active = TRUE
            """)
            active_codes = int(cursor.fetchone()["active_codes"])

            cursor.execute("""
                SELECT COALESCE(SUM(usage_count), 0) AS total_uses
                FROM marketing.influencer_codes
            """)
            total_uses = int(cursor.fetchone()["total_uses"])
        else:
            cursor.execute("""
                SELECT COUNT(*) AS active_codes
                FROM marketing.influencers
                WHERE status = 'active'
            """)
            active_codes = int(cursor.fetchone()["active_codes"])

            cursor.execute("""
                SELECT COALESCE(COUNT(t.id) FILTER (WHERE t.status = 'succeeded'), 0) AS total_uses
                FROM marketing.influencers i
                LEFT JOIN payments.stripe_transactions t
                    ON t.influencer_code = i.referral_code
            """)
            total_uses = int(cursor.fetchone()["total_uses"])

        if has_referrals:
            # Daily usage from referrals for the requested range.
            cursor.execute("""
                SELECT DATE_TRUNC('day', referred_at) AS day, COUNT(*) AS usage
                FROM marketing.referrals
                WHERE referred_at >= NOW() - (%s || ' days')::interval
                GROUP BY day
                ORDER BY day
            """, (range_days,))
            raw_series = cursor.fetchall()
            series_map = {row["day"].date().isoformat(): int(row["usage"]) for row in raw_series}
        else:
            series_map = {}

        # Fill missing dates.
        from datetime import datetime, timedelta
        today = datetime.utcnow().date()
        timeseries = []
        for i in range(range_days - 1, -1, -1):
            day = (today - timedelta(days=i)).isoformat()
            usage = series_map.get(day, 0)
            timeseries.append({
                "date": day,
                "usage": usage,
                "revenue_cents": 0,
                "commission_cents": 0,
            })

        if has_influencer_codes:
            cursor.execute("""
                SELECT
                    ic.code,
                    i.name AS influencer_name,
                    ic.usage_count
                FROM marketing.influencer_codes ic
                JOIN marketing.influencers i ON i.id = ic.influencer_id
                ORDER BY ic.usage_count DESC
                LIMIT 10
            """)
        else:
            cursor.execute("""
                SELECT
                    i.referral_code AS code,
                    i.name AS influencer_name,
                    COALESCE(COUNT(t.id) FILTER (WHERE t.status = 'succeeded'), 0) AS usage_count
                FROM marketing.influencers i
                LEFT JOIN payments.stripe_transactions t
                    ON t.influencer_code = i.referral_code
                WHERE i.referral_code IS NOT NULL
                GROUP BY i.id
                ORDER BY usage_count DESC
                LIMIT 10
            """)
        top_codes = []
        for row in cursor.fetchall():
            top_codes.append({
                "code": row["code"],
                "influencer_name": row["influencer_name"],
                "usage_count": int(row["usage_count"] or 0),
                "revenue_cents": 0,
                "commission_cents": 0,
            })

        return {
            "kpis": {
                "active_codes": active_codes,
                "total_uses": total_uses,
                "estimated_commission_cents": 0,
            },
            "timeseries": timeseries,
            "top_codes": top_codes,
        }
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@router.post("/admin/influencers", tags=["Admin"])
async def admin_create_influencer(
    payload: Dict[str, Any] = Body(...),
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    if not payload.get("name") or not payload.get("referral_code"):
        raise HTTPException(status_code=400, detail="name and referral_code are required")
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO marketing.influencers (name, referral_code, status)
            VALUES (%s, %s, %s)
            RETURNING id
        """, (
            payload["name"],
            payload["referral_code"].upper(),
            payload.get("status", "active")
        ))
        influencer_id = cursor.fetchone()[0]
        conn.commit()
        return {"success": True, "id": influencer_id}
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
        raise HTTPException(status_code=409, detail="Referral code already exists")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.patch("/admin/influencers/{influencer_id}", tags=["Admin"])
async def admin_update_influencer(
    influencer_id: int,
    payload: Dict[str, Any] = Body(...),
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    allowed = {"name", "referral_code", "status"}
    updates = {k: v for k, v in payload.items() if k in allowed}
    if not updates:
        raise HTTPException(status_code=400, detail="No valid fields to update")
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor()
        set_parts = [f"{k} = %s" for k in updates.keys()]
        values = list(updates.values())
        values.append(influencer_id)
        cursor.execute(f"""
            UPDATE marketing.influencers
            SET {", ".join(set_parts)}
            WHERE id = %s
        """, values)
        conn.commit()
        return {"success": True}
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.delete("/admin/influencers/{influencer_id}", tags=["Admin"])
async def admin_delete_influencer(
    influencer_id: int,
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor()
        cursor.execute("DELETE FROM marketing.influencers WHERE id = %s", (influencer_id,))
        conn.commit()
        return {"success": True}
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.get("/admin/influencers/{influencer_id}/users", tags=["Admin"])
async def admin_influencer_users(
    influencer_id: int,
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT
                u.user_id,
                u.username,
                u.email,
                u.full_name,
                u.created_at,
                COUNT(t.transaction_id) AS transaction_count,
                COALESCE(SUM(t.amount_cents) FILTER (WHERE t.status = 'succeeded'), 0) AS revenue_cents
            FROM payments.stripe_transactions t
            JOIN marketing.influencers i ON t.influencer_code = i.referral_code
            JOIN auth.users u ON u.user_id = t.user_id
            WHERE i.id = %s
            GROUP BY u.user_id
            ORDER BY revenue_cents DESC
        """, (influencer_id,))
        users = cursor.fetchall()
        return {"success": True, "users": users}
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.get("/admin/revenue-report", tags=["Admin"])
async def admin_revenue_report(
    current_user: dict = Depends(get_current_user_from_bearer)
):
    _ensure_admin(current_user)
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT
                COUNT(*) FILTER (WHERE status = 'succeeded') AS successful_transactions,
                COALESCE(SUM(amount_cents) FILTER (WHERE status = 'succeeded'), 0) AS total_revenue_cents
            FROM payments.stripe_transactions
        """)
        summary = cursor.fetchone()
        cursor.execute("""
            SELECT plan_key, COUNT(*) AS count, COALESCE(SUM(amount_cents), 0) AS revenue_cents
            FROM payments.stripe_transactions
            WHERE status = 'succeeded'
            GROUP BY plan_key
            ORDER BY revenue_cents DESC
        """)
        by_plan = cursor.fetchall()
        return {"success": True, "summary": summary, "by_plan": by_plan}
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.get("/admin/revenue", tags=["Admin"])
async def admin_revenue(
    current_user: dict = Depends(get_current_user_from_bearer)
):
    # Backward-compatible alias for UI integrations expecting /admin/revenue.
    return await admin_revenue_report(current_user)


@router.get("/influencers/validate", tags=["Influencers"])
async def validate_influencer_code(
    code: str = Query(..., min_length=1)
):
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT id, name, referral_code, status
            FROM marketing.influencers
            WHERE referral_code = %s
        """, (code.upper(),))
        row = cursor.fetchone()
        if not row or row.get("status") != "active":
            return {"success": True, "valid": False}
        return {"success": True, "valid": True, "influencer": row}
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
