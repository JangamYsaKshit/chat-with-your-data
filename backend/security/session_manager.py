
import streamlit as st

from backend.security.authentication import authenticate_user


def initialize_session():
    """
    Initialize authentication state.

    If a logout was requested during the previous run,
    clear the user's application and authentication state
    before any widgets are created.
    """

    if st.session_state.pop("clear_user_session_on_next_run", False):
        clear_user_session_data(clear_auth_forms=True)

    if "authenticated" not in st.session_state:
        st.session_state["authenticated"] = False

    if "current_user" not in st.session_state:
        st.session_state["current_user"] = None


def clear_user_session_data(clear_auth_forms=False):
    """
    Clear user-specific application state.

    Authentication form fields are cleared when logging out.
    """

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

    # Clear dynamically generated conversation widget keys.
    dynamic_prefixes = (
        "rename_conversation_form_",
        "delete_conversation_button_",
    )

    for key in list(st.session_state.keys()):
        if key.startswith(dynamic_prefixes):
            st.session_state.pop(key, None)


def login_user(email, password):
    """Authenticate a user and initialize their session."""

    success, result = authenticate_user(email, password)

    if success:
        # Remove application data from any previous session.
        clear_user_session_data(clear_auth_forms=False)

        st.session_state["authenticated"] = True
        st.session_state["current_user"] = result

        return True, "Login successful."

    return False, result


def logout_user():
    """
    Log out the current user.

    Defer widget-state cleanup until the next rerun because
    Streamlit does not allow deleting widget state after
    the corresponding widgets have been instantiated.
    """

    st.session_state["authenticated"] = False
    st.session_state["current_user"] = None

    st.session_state["clear_user_session_on_next_run"] = True


def is_authenticated():
    """Check whether a valid authenticated user exists."""

    return (
        st.session_state.get("authenticated", False)
        and st.session_state.get("current_user") is not None
    )


def get_current_user():
    """Return the authenticated user without exposing password data."""

    if not is_authenticated():
        return None

    return st.session_state["current_user"]
