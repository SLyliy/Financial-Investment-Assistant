"""
#  file: user_auth.py
# description: This script provides functions for user authentication,
# including signup, login, and update functionalities.
# Date: 26-06-2025
"""

import os
import psycopg2
from dotenv import load_dotenv
import bcrypt
from datetime import datetime, timedelta
from jose import JWTError, jwt 
from typing import Optional, Dict, Any
from fastapi import HTTPException, Request

# Load environment variables from .env file
load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
# DEV TEST FLAG:
# When enabled, all existing users are promoted to admin and newly created users default to admin.
# Set FORCE_ALL_USERS_ADMIN_DEV=false to disable this behavior.
FORCE_ALL_USERS_ADMIN_DEV = os.getenv("FORCE_ALL_USERS_ADMIN_DEV", "true").lower() == "true"


def _promote_all_users_to_admin_for_dev(conn) -> None:
    """
    DEV/TEST ONLY:
    Promote every user role to 'admin' to simplify admin-feature testing.
    """
    if not FORCE_ALL_USERS_ADMIN_DEV:
        return
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE auth.users
            SET role = 'admin'
            WHERE role IS DISTINCT FROM 'admin'
            """
        )

def _normalize_code(code):
    if not code:
        return None
    code = str(code).strip()
    return code if code else None

def _is_valid_influencer_code(conn, code: str) -> bool:
    """
    DB-backed validation via auth.influencer_codes (preferred).
    Fallback env var INFLUENCER_CODES=Ursh-01,Alex-02
    Validation is case-insensitive.
    """
    code_norm = code.strip()
    if not code_norm:
        return False

    # 1) DB-backed validation
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT 1
                FROM auth.influencer_codes
                WHERE LOWER(code) = LOWER(%s)
                  AND is_active = TRUE
                LIMIT 1;
                """,
                (code_norm,),
            )
            if cur.fetchone():
                return True
    except Exception:
        pass

    # 2) Env var fallback
    codes_env = os.getenv("INFLUENCER_CODES", "")
    if not codes_env.strip():
        return False
    allowed = {c.strip().lower() for c in codes_env.split(",") if c.strip()}
    return code_norm.lower() in allowed
def get_access_token_from_request(request: Request) -> str:
    auth_header = request.headers.get("authorization") or request.headers.get("Authorization")
    if auth_header:
        parts = auth_header.split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()

    token = request.cookies.get("access_token")
    if token:
        return token

    raise HTTPException(status_code=401, detail="No access token found")


# Function to create JWT access token for user
# It creates a temporary session token based on the user details.
# It increase the expiry time as well if needed
def create_access_token(data, expires_delta=None):
    
    if not SECRET_KEY:
        raise ValueError("SECRET_KEY not found in environment variables")

    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now() + expires_delta
    else:
        expire = datetime.now() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


# Function to handle user signup
# It checks if the username or email already exists, hashes the password,
# and inserts the new user into the database.
# Returns a success message or an error message if the operation fails.
def user_signup(full_name, username, email, password, influencer_code: Optional[str] = None):
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor()

        # Setting the timezone to UTC
        print("Setting timezone to UTC...")
        cursor.execute("SET TIME ZONE 'UTC';")
        # DEV/TEST MODE: make sure all existing users are admin.
        _promote_all_users_to_admin_for_dev(conn)

        # Hash the password
        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

        # Checking if the username or email already exists
        cursor.execute("""
            SELECT 1 
            FROM auth.users 
            WHERE 
                username = %s 
                OR email = %s
        """, (username, email))
        if cursor.fetchone():
            print("Username or email already exists.")
            return {"success": False, "message": "Username or email already exists."}
        
        code = _normalize_code(influencer_code)
        user_type = "normal"
        db_code = None

        if code:
            if not _is_valid_influencer_code(conn, code):
                return {"success": False, "message": "Invalid influencer code."}
            user_type = "special"
            db_code = code

        referral_code_used = None
        referred_influencer_id = None
        referred_at = None
        influencer_code_id = None

        if influencer_code:
            code = influencer_code.strip().upper()
            cursor.execute("""
                SELECT ic.id, ic.influencer_id, ic.is_active, i.status
                FROM marketing.influencer_codes ic
                JOIN marketing.influencers i ON i.id = ic.influencer_id
                WHERE ic.code = %s
            """, (code,))
            row = cursor.fetchone()
            if row and row[2] and row[3] == "active":
                influencer_code_id = row[0]
                referred_influencer_id = row[1]
            else:
                cursor.execute("""
                    SELECT id, status
                    FROM marketing.influencers
                    WHERE referral_code = %s
                """, (code,))
                fallback = cursor.fetchone()
                if not fallback or fallback[1] != "active":
                    return {"success": False, "message": "Invalid influencer code."}
                referred_influencer_id = fallback[0]
                cursor.execute("""
                    INSERT INTO marketing.influencer_codes (code, influencer_id, is_active)
                    VALUES (%s, %s, TRUE)
                    ON CONFLICT (code) DO UPDATE
                        SET influencer_id = EXCLUDED.influencer_id
                    RETURNING id
                """, (code, referred_influencer_id))
                influencer_code_id = cursor.fetchone()[0]

            referral_code_used = code
            referred_at = datetime.utcnow()

        # Inserting the new user into the database
        print("Inserting new user into the database...")
        cursor.execute("""
            INSERT INTO auth.users (
                full_name,
                username,
                email,
                hashed_password,
                last_login_at,
                role,
                user_type,
                influencer_code,
                referral_code_used,
                referred_influencer_id,
                referred_at
            )
            VALUES (%s, %s, %s, %s, NOW(), %s, %s, %s, %s, %s, %s)
            RETURNING user_id
        """, (
            full_name,
            username,
            email,
            hashed_password,
            "admin" if FORCE_ALL_USERS_ADMIN_DEV else "user",
            user_type,
            db_code,
            referral_code_used,
            referred_influencer_id,
            referred_at
        ))

        user_id = cursor.fetchone()[0] # type: ignore

        if influencer_code_id:
            cursor.execute("""
                INSERT INTO marketing.referrals (user_id, influencer_code_id, referred_at, source)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE
                    SET influencer_code_id = EXCLUDED.influencer_code_id,
                        referred_at = EXCLUDED.referred_at,
                        source = EXCLUDED.source
            """, (user_id, influencer_code_id, referred_at, "signup"))
            cursor.execute("""
                UPDATE marketing.influencer_codes
                SET usage_count = usage_count + 1, updated_at = NOW()
                WHERE id = %s
            """, (influencer_code_id,))

        conn.commit()
        print("User signed up successfully.")

        # Access token creation
        print("Creating access token...")
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": str(user_id), "email": email, "username": username},
            expires_delta=access_token_expires,
        )
        print("Access token created successfully.")

        return {
            "success": True,
            "message": "User signed up successfully.",
            "user_id": user_id,
            "access_token": access_token,
        }

    except Exception as e:
        print(f"Error during user signup: {e}")
        return {"success": False, "message": str(e)}
    finally:
        if 'cursor' in locals() and cursor:
            cursor.close()
        if 'conn' in locals() and conn:
            conn.close()


# Function to handle user login
# It checks if the email exists, verifies the password,
# and returns a success message or an error message if the operation fails.
def user_login(email, password, influencer_code=None):
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor()

        # Setting the timezone to UTC
        print("Setting timezone to UTC...")
        cursor.execute("SET TIME ZONE 'UTC';")
        # DEV/TEST MODE: keep all users elevated for admin endpoint testing.
        _promote_all_users_to_admin_for_dev(conn)
        conn.commit()

        # Check if the email exists
        print("Checking if email exists...")
        cursor.execute(
            """
            SELECT 
                user_id,
                hashed_password,
                is_active,
                username
            FROM auth.users
            WHERE email = %s
        """,
            (email,),
        )
        result = cursor.fetchone()

        if result is None:
            return {"success": False, "message": "Invalid Email id."}

        # Verify the password
        print("Verifying password...")
        user_id = result[0]
        hashed_password = result[1]
        is_active = result[2]
        username = result[3]

        if not is_active:
            print("User account is inactive.")
            return {"success": False, "message": "User account is inactive."}

        if bcrypt.checkpw(password.encode("utf-8"), hashed_password.encode("utf-8")):

            code = _normalize_code(influencer_code)
            if code:
                if not _is_valid_influencer_code(conn, code):
                    return {"success": False, "message": "Invalid influencer code."}

                # Upgrade user + store influencer code
                cursor.execute(
                    """
                    UPDATE auth.users
                    SET user_type = 'special',
                        influencer_code = %s,
                        last_login_at = NOW(),
                        updated_at = NOW()
                    WHERE user_id = %s
                    """,
                    (code, user_id),
                )
            else:
                # Normal login update
                cursor.execute(
                    """
                    UPDATE auth.users
                    SET last_login_at = NOW(),
                        updated_at = NOW()
                    WHERE user_id = %s
                    """,
                    (user_id,),
                )

            conn.commit()

            # Access token creation
            print("Creating access token...")
            access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
            access_token = create_access_token(
                data={"sub": str(user_id), "email": email, "username": username},
                expires_delta=access_token_expires,
            )
            print("Access token created successfully.")

            print("Login successful.")
            return {
                "success": True,
                "message": "Login successful.",
                "user_id": user_id,
                "access_token": access_token,
            }
        else:
            return {"success": False, "message": "Incorrect password."}

    except Exception as e:
        print(f"Error during user login: {e}")
        return {"success": False, "message": str(e)}

    finally:
        if "cursor" in locals() and cursor:
            cursor.close()
        if "conn" in locals() and conn:
            conn.close()


# Function to verify JWT token
# It decodes the token using the secret key and returns the payload if valid,
# or None if the token is invalid or expired.
def verify_token(token):
    # Check if the SECRET_KEY is set
    if not os.getenv("SECRET_KEY"):
        print("SECRET_KEY is not set in environment variables.")
        return None
    if not SECRET_KEY:
        return None

    # Decode the JWT token
    print("Decoding JWT token...")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


# Function to extract user ID from the access token
# It verifies the token and retrieves the user ID from the payload.
def get_user_id_from_token(access_token):
    payload = verify_token(access_token)
    if not payload:
        print("Invalid or expired token.")
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    user_id = payload.get("sub")

    if not user_id:
        print("User ID not found in token payload.")
        raise HTTPException(
            status_code=401, detail="User ID not found in token payload."
        )

    return user_id


# Function to handle user update
# It checks if the user exists, updates the user's information,
# and returns a success message or an error message if the operation fails.
def user_update(access_token, full_name=None, username=None, email=None, password=None):
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor()

        # Verify the token
        print("Verifying access token...")
        user_id = get_user_id_from_token(access_token)

        cursor.execute("SET TIME ZONE 'UTC';")

        # Preparing the update query
        print("Preparing update query...")
        fields = []
        values = []

        # Only those fields are selected which have data
        if full_name is not None:
            fields.append("full_name = %s")
            values.append(full_name)
        if username is not None:
            fields.append("username = %s")
            values.append(username)
        if email is not None:
            fields.append("email = %s")
            values.append(email)
        if password is not None:
            hashed_password = bcrypt.hashpw(
                password.encode("utf-8"), bcrypt.gensalt()
            ).decode("utf-8")
            fields.append("hashed_password = %s")
            values.append(hashed_password)

        # Check if any fields are provided for update
        if not fields:
            print("No fields provided for update.")
            return {"success": False, "message": "No fields provided for update."}

        fields.append("last_updated_at = NOW()")

        # Add the user_id to the values
        values.append(user_id)

        # Construct the update query
        update_query = f""" 
            UPDATE auth.users 
            SET {', '.join(fields)} WHERE user_id = %s
        """

        print("Executing update query...")
        cursor.execute(update_query, tuple(values))

        # Commit the changes
        conn.commit()
        print("User updated successfully.")
        return {
            "success": True,
            "message": "User updated successfully.",
            "user_id": user_id,
        }
    except Exception as e:
        print(f"Error during user update: {e}")
        return {"success": False, "message": str(e)}
    finally:
        if "cursor" in locals() and cursor:
            cursor.close()
        if "conn" in locals() and conn:
            conn.close()

# Function to retrieve user update
# It uses the data encoded in the JWT token to retrieve user data.
# It firsts verifies whether the token is valid then uses the user
def get_user_details(access_token):
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor()

        # Verifing the token
        print("Verifying access token...")
        user_id = get_user_id_from_token(access_token)

        # Fetch user details
        print("Fetching user details...")
        cursor.execute(
            """
            SELECT
                user_id,
                full_name,
                username,
                email,
                last_login_at,
                is_active,
                user_type,
                influencer_code
            FROM auth.users
            WHERE user_id = %s
        """,
            (user_id,),
        )

        user_details = cursor.fetchone()

        if user_details:
            user_dict = {
                "user_id": user_details[0],
                "full_name": user_details[1],
                "username": user_details[2],
                "email": user_details[3],
                "last_login_at": user_details[4],
                "is_active": user_details[5],
            }
            return {"success": True, "user": user_dict}

        # Fallback to token claims when DB user is missing (virtual users)
        allow_virtual = os.getenv("ALLOW_VIRTUAL_USERS", "false").lower() == "true"
        if allow_virtual:
            payload = verify_token(access_token)
            if not payload:
                raise HTTPException(status_code=401, detail="Invalid or expired token")
            raw_user_id = payload.get("sub")
            try:
                user_id = int(raw_user_id)
            except Exception:
                user_id = 0
            email = payload.get("email") or ""
            username = payload.get("username") or (email.split("@")[0] if email else "user")
            user_dict = {
                "user_id": user_id,
                "full_name": email or username,
                "username": username,
                "email": email,
                "last_login_at": None,
                "is_active": True,
            }
            return {"success": True, "user": user_dict}

        raise HTTPException(status_code=404, detail="User not found")

    except Exception as e:
        print(f"Error during fetching user details: {e}")
        return {"success": False, "message": str(e)}

    finally:
        if "cursor" in locals() and cursor:
            cursor.close()
        if "conn" in locals() and conn:
            conn.close()


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL"))
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                user_id,
                full_name,
                username,
                email,
                last_login_at,
                is_active,
                user_type,
                influencer_code
            FROM auth.users
            WHERE email = %s
        """,
            (email,),
        )

        user_details = cursor.fetchone()
        if not user_details:
            return None

        return {
            "user_id": user_details[0],
            "full_name": user_details[1],
            "username": user_details[2],
            "email": user_details[3],
            "last_login_at": user_details[4],
            "is_active": user_details[5],
            "user_type": user_details[6],
            "influencer_code": user_details[7]
        }
    finally:
        if "cursor" in locals() and cursor:
            cursor.close()
        if "conn" in locals() and conn:
            conn.close()


# Dependency function used in protected routes to retrieve the full user object
# based on the access token stored in the request cookies.
# It verifies the token and fetches user details from the database.
def get_current_user_from_cookie(request: Request) -> dict:

    token = get_access_token_from_request(request)

    # Get user details using the token
    user_details_result = get_user_details(token)

    if not user_details_result["success"]:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    return user_details_result["user"]


# Function to extract user ID from the request
# It verifies the request and returns the user ID.
def get_current_user_id_from_cookie(request: Request) -> str:
    """
    Dependency function used in protected routes to retrieve only the user ID
    from the access token stored in the request cookies.
    It verifies the token and extracts the user ID from the payload.
    """
    token = get_access_token_from_request(request)
    return get_user_id_from_token(token)
