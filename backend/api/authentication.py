
import os

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr

from backend.security.authentication import authenticate_user
from backend.security.session_manager import (
    SESSION_COOKIE_NAME,
    SESSION_DURATION_DAYS,
    create_persistent_session,
    validate_persistent_session,
    revoke_persistent_session,
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

COOKIE_SECURE = (
    os.getenv("COOKIE_SECURE", "false").strip().lower() == "true"
)

# HTTPS deployment:
# COOKIE_SECURE=true
# COOKIE_SAMESITE=none
#
# Local development:
# COOKIE_SECURE=false
# COOKIE_SAMESITE=lax

COOKIE_SAMESITE = os.getenv(
    "COOKIE_SAMESITE",
    "none" if COOKIE_SECURE else "lax",
).strip().lower()

if COOKIE_SAMESITE not in ("lax", "strict", "none"):
    raise ValueError(
        "COOKIE_SAMESITE must be lax, strict, or none."
    )

if COOKIE_SAMESITE == "none" and not COOKIE_SECURE:
    raise ValueError(
        "COOKIE_SECURE must be true when COOKIE_SAMESITE is none."
    )


# Local development origins
FRONTEND_ORIGINS = [
    "http://localhost:8501",
    "http://127.0.0.1:8501",
    "http://localhost:8502",
    "http://127.0.0.1:8502",
]

# Add deployed Streamlit frontend URL through environment variable.
# Example:
# FRONTEND_URL=https://your-frontend.up.railway.app

FRONTEND_URL = os.getenv("FRONTEND_URL", "").strip()

if FRONTEND_URL:
    FRONTEND_ORIGINS.extend(
        origin.strip().rstrip("/")
        for origin in FRONTEND_URL.split(",")
        if origin.strip()
    )

# Remove duplicate origins
FRONTEND_ORIGINS = list(set(FRONTEND_ORIGINS))


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="Chat With Your Data - Authentication API",
    description="Authentication and persistent session management.",
    version="1.0.0",
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# --------------------------------------------------
# COOKIE HELPERS
# --------------------------------------------------

def set_session_cookie(response: Response, token: str):
    """Set a persistent HTTP-only authentication cookie."""

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_DURATION_DAYS * 24 * 60 * 60,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/",
    )


def clear_session_cookie(response: Response):
    """Delete the persistent authentication cookie."""

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
    )


# --------------------------------------------------
# LOGIN ENDPOINT
# --------------------------------------------------

@app.post("/auth/login")
def login(
    login_data: LoginRequest,
    response: Response,
):
    """Authenticate a user and create a persistent session."""

    success, result = authenticate_user(
        login_data.email,
        login_data.password,
    )

    if not success:
        raise HTTPException(
            status_code=401,
            detail=result,
        )

    user = result

    session_created, session_result = create_persistent_session(
        user["user_id"]
    )

    if not session_created:
        raise HTTPException(
            status_code=500,
            detail="Unable to create your login session.",
        )

    # The raw token is sent only through the HTTP-only cookie.
    # MySQL stores only the token hash.
    set_session_cookie(response, session_result)

    return {
        "message": "Login successful.",
        "user": {
            "user_id": user["user_id"],
            "username": user["username"],
            "email": user["email"],
        },
    }


# --------------------------------------------------
# SESSION VALIDATION ENDPOINT
# --------------------------------------------------

@app.get("/auth/session")
def check_session(
    request: Request,
    response: Response,
):
    """Validate the browser's persistent session."""

    token = request.cookies.get(SESSION_COOKIE_NAME)

    if not token:
        raise HTTPException(
            status_code=401,
            detail="No active session.",
        )

    user = validate_persistent_session(token)

    if user is None:
        clear_session_cookie(response)

        raise HTTPException(
            status_code=401,
            detail="Session is invalid or expired.",
        )

    return {
        "authenticated": True,
        "user": {
            "user_id": user["user_id"],
            "username": user["username"],
            "email": user["email"],
        },
    }


# --------------------------------------------------
# LOGOUT ENDPOINT
# --------------------------------------------------

@app.post("/auth/logout")
def logout(
    request: Request,
    response: Response,
):
    """Revoke the current session and delete its cookie."""

    token = request.cookies.get(SESSION_COOKIE_NAME)

    if token:
        revoked = revoke_persistent_session(token)

        if not revoked:
            raise HTTPException(
                status_code=500,
                detail="Unable to complete logout. Please try again.",
            )

    clear_session_cookie(response)

    return {
        "message": "Logout successful.",
        "authenticated": False,
    }
