
import streamlit as st

from backend.security.authentication import authenticate_user


def initialize_session():
    """Initialize authentication-related session state."""

    if "authenticated" not in st.session_state:
        st.session_state["authenticated"] = False

    if "current_user" not in st.session_state:
        st.session_state["current_user"] = None


def clear_user_session_data(clear_auth_forms=False):
    """
    Clear user-specific application data.

    Args:
        clear_auth_forms:
            If True, also clear login and registration form values.
            Use True during logout.
            Use False during login to avoid modifying active login widgets.
    """

    # Dataset page data
    keys_to_clear = [
        "selected_dataset",
        "dataset_preview_limit",
        "confirm_dataset_deletion",
        "dataset_delete_message",
        "dataset_uploader",

        # AI Data Analyst page data
        "ai_query_cache",
        "ai_selected_dataset",
        "ai_active_dataset_id",
        "ai_active_conversation_id",
        "ai_conversation_selector",
        "confirm_conversation_deletion",
        "conversation_rename_message",
        "conversation_delete_message",

        # Analytics page data
        "analytics_selected_dataset",
    ]

    # Authentication form data is cleared only during logout.
    if clear_auth_forms:
        keys_to_clear.extend([
            "login_email",
            "login_password",
            "registration_username",
            "registration_email",
            "registration_password",
            "registration_password_confirm",
        ])

    # Remove stored session values.
    for key in keys_to_clear:
        st.session_state.pop(key, None)

    # Clear dynamically generated conversation widget keys.
    dynamic_prefixes = (
        "rename_conversation_form_",
        "delete_conversation_button_",
    )

    for key in list(st.session_state.keys()):
        if key.startswith(dynamic_prefixes):
            st.session_state.pop(key, None)


def login_user(email, password):
    """Authenticate a user and store safe user details in session state."""

    success, result = authenticate_user(email, password)

    if success:

        # Clear previous application data without touching
        # the currently active login form widgets.
        clear_user_session_data(clear_auth_forms=False)

        st.session_state["authenticated"] = True
        st.session_state["current_user"] = result

        return True, "Login successful."

    return False, result


def logout_user():
    """Log out the current user and clear user-specific session data."""

    # Clear application data and authentication form values.
    clear_user_session_data(clear_auth_forms=True)

    st.session_state["authenticated"] = False
    st.session_state["current_user"] = None


def is_authenticated():
    """Check whether a user is authenticated."""

    return (
        st.session_state.get("authenticated", False)
        and st.session_state.get("current_user") is not None
    )


def get_current_user():
    """Return the authenticated user's safe details."""

    if not is_authenticated():
        return None

    return st.session_state["current_user"]
