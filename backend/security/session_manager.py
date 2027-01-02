import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import streamlit as st
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.db_connection import engine
from backend.security.authentication import authenticate_user


SESSION_COOKIE_NAME = "chat_with_your_data_session"
SESSION_DURATION_DAYS = 7


def _current_utc_time():
    """Return the current UTC time as a naive datetime for MySQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash_token(token):
    """Create a SHA-256 hash of a session token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_persistent_session(user_id):
    """Create a persistent session. Only its token hash is stored."""
    if (
        not isinstance(user_id, int)
        or isinstance(user_id, bool)
        or user_id <= 0
    ):
        return False, "Invalid user account."

    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)

    created_at = _current_utc_time()
    expires_at = created_at + timedelta(days=SESSION_DURATION_DAYS)

    try:
        with engine.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO user_sessions (
                        user_id,
                        token_hash,
                        expires_at,
                        last_used_at
                    )
                    VALUES (
                        :user_id,
                        :token_hash,
                        :expires_at,
                        :last_used_at
                    )
                """),
                {
                    "user_id": user_id,
                    "token_hash": token_hash,
                    "expires_at": expires_at,
                    "last_used_at": created_at,
                },
            )

        return True, raw_token

    except SQLAlchemyError:
        return False, "Unable to create a login session."


def validate_persistent_session(raw_token):
    """Validate a browser session token and return safe user details."""
    if not isinstance(raw_token, str) or not raw_token:
        return None

    token_hash = _hash_token(raw_token)
    current_time = _current_utc_time()

    try:
        with engine.begin() as connection:
            result = connection.execute(
                text("""
                    SELECT
                        u.user_id,
                        u.username,
                        u.email
                    FROM user_sessions AS s
                    INNER JOIN users AS u
                        ON s.user_id = u.user_id
                    WHERE s.token_hash = :token_hash
                      AND s.expires_at > :current_time
                      AND s.revoked_at IS NULL
                    LIMIT 1
                """),
                {
                    "token_hash": token_hash,
                    "current_time": current_time,
                },
            )

            user = result.mappings().first()

            if user is None:
                return None

            connection.execute(
                text("""
                    UPDATE user_sessions
                    SET last_used_at = :last_used_at
                    WHERE token_hash = :token_hash
                """),
                {
                    "last_used_at": current_time,
                    "token_hash": token_hash,
                },
            )

            return dict(user)

    except SQLAlchemyError:
        return None


def revoke_persistent_session(raw_token):
    """Revoke a persistent session using its raw token."""
    if not isinstance(raw_token, str) or not raw_token:
        return False

    token_hash = _hash_token(raw_token)

    try:
        with engine.begin() as connection:
            connection.execute(
                text("""
                    UPDATE user_sessions
                    SET revoked_at = :revoked_at
                    WHERE token_hash = :token_hash
                      AND revoked_at IS NULL
                """),
                {
                    "revoked_at": _current_utc_time(),
                    "token_hash": token_hash,
                },
            )

        return True

    except SQLAlchemyError:
        return False


def get_browser_session_token():
    """
    Read a cookie visible to the Streamlit server, if available.

    The deployed cross-domain authentication flow does not depend on
    this function. The browser component checks the cookie with FastAPI.
    """
    try:
        return st.context.cookies.get(SESSION_COOKIE_NAME)
    except Exception:
        return None


def initialize_session():
    """
    Initialize Streamlit's local authentication state.

    Do not validate the Render cookie here. The Streamlit server and
    Render API are on different domains, so the browser-side component
    must perform the session check with the API.
    """
    if st.session_state.pop("clear_user_session_on_next_run", False):
        clear_user_session_data(clear_auth_forms=True)

    st.session_state.setdefault("authenticated", False)
    st.session_state.setdefault("current_user", None)


def clear_user_session_data(clear_auth_forms=False):
    """Clear user-specific application and widget state."""
    keys_to_clear = [
        "selected_dataset",
        "dataset_preview_limit",
        "confirm_dataset_deletion",
        "dataset_delete_message",
        "dataset_uploader",
        "ai_query_cache",
        "ai_selected_dataset",
        "ai_active_dataset_id",
        "ai_active_conversation_id",
        "ai_conversation_selector",
        "confirm_conversation_deletion",
        "conversation_rename_message",
        "conversation_delete_message",
        "analytics_selected_dataset",
        "password_change_success",
        "reset_password_form",
    ]

    if clear_auth_forms:
        keys_to_clear.extend([
            "login_email",
            "login_password",
            "registration_username",
            "registration_email",
            "registration_password",
            "registration_password_confirm",
            "change_current_password",
            "change_new_password",
            "change_confirm_new_password",
        ])

    for key in keys_to_clear:
        st.session_state.pop(key, None)

    dynamic_prefixes = (
        "rename_conversation_form_",
        "delete_conversation_button_",
    )

    for key in list(st.session_state.keys()):
        if key.startswith(dynamic_prefixes):
            st.session_state.pop(key, None)


def login_user(email, password):
    """Legacy local login helper."""
    success, result = authenticate_user(email, password)

    if success:
        clear_user_session_data(clear_auth_forms=False)
        st.session_state["authenticated"] = True
        st.session_state["current_user"] = result
        return True, "Login successful."

    return False, result


def logout_user():
    """
    Clear the local Streamlit session.

    The browser-side logout action is responsible for revoking the
    persistent API session and deleting the HTTP-only cookie.
    """
    raw_token = get_browser_session_token()

    if raw_token:
        revoke_persistent_session(raw_token)

    st.session_state["authenticated"] = False
    st.session_state["current_user"] = None
    st.session_state["clear_user_session_on_next_run"] = True


def is_authenticated():
    """Check whether an authenticated user exists."""
    return (
        st.session_state.get("authenticated", False)
        and st.session_state.get("current_user") is not None
    )


def get_current_user():
    """Return safe authenticated user details."""
    if not is_authenticated():
        return None

    return st.session_state["current_user"]