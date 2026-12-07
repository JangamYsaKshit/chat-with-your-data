
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import streamlit as st
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.db_connection import engine
from backend.security.authentication import authenticate_user


# Persistent session configuration
SESSION_COOKIE_NAME = "chat_with_your_data_session"
SESSION_DURATION_DAYS = 7


def _current_utc_time():
    """Return the current UTC time as a naive datetime for MySQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash_token(token):
    """Create a SHA-256 hash of a session token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_persistent_session(user_id):
    """
    Create a persistent session for an authenticated user.

    Returns:
        (True, raw_token) if successful.
        (False, error_message) if unsuccessful.

    Only the token hash is stored in MySQL.
    """

    if (
        not isinstance(user_id, int)
        or isinstance(user_id, bool)
        or user_id <= 0
    ):
        return False, "Invalid user account."

    # Generate a cryptographically secure random token.
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)

    created_at = _current_utc_time()
    expires_at = created_at + timedelta(
        days=SESSION_DURATION_DAYS
    )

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
                }
            )

        return True, raw_token

    except SQLAlchemyError:
        return False, "Unable to create a login session."


def validate_persistent_session(raw_token):
    """
    Validate a browser session token against MySQL.

    Returns:
        User details if the session is valid.
        None if the session is invalid, expired or revoked.
    """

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
                }
            )

            user = result.mappings().first()

            if user is None:
                return None

            # Update the last activity timestamp.
            connection.execute(
                text("""
                    UPDATE user_sessions
                    SET last_used_at = :last_used_at
                    WHERE token_hash = :token_hash
                """),
                {
                    "last_used_at": current_time,
                    "token_hash": token_hash,
                }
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
                }
            )

        return True

    except SQLAlchemyError:
        return False


def get_browser_session_token():
    """Read the persistent session cookie sent to Streamlit."""

    try:
        return st.context.cookies.get(SESSION_COOKIE_NAME)
    except Exception:
        return None


def initialize_session():
    """
    Initialize authentication state.

    Restore the user from a valid persistent browser session
    when one is available.
    """

    if st.session_state.pop("clear_user_session_on_next_run", False):
        clear_user_session_data(clear_auth_forms=True)

    if "authenticated" not in st.session_state:
        st.session_state["authenticated"] = False

    if "current_user" not in st.session_state:
        st.session_state["current_user"] = None

    # Check for a persistent browser session.
    raw_token = get_browser_session_token()

    if raw_token:
        user = validate_persistent_session(raw_token)

        if user:
            st.session_state["authenticated"] = True
            st.session_state["current_user"] = user

        else:
            st.session_state["authenticated"] = False
            st.session_state["current_user"] = None
            clear_user_session_data()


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
    """Authenticate a user and initialize their application session."""

    success, result = authenticate_user(email, password)

    if success:
        clear_user_session_data(clear_auth_forms=False)

        st.session_state["authenticated"] = True
        st.session_state["current_user"] = result

        return True, "Login successful."

    return False, result


def logout_user():
    """Log out the current user and revoke their persistent session."""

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
