
import os

import streamlit.components.v1 as components


# --------------------------------------------------
# COMPONENT CONFIGURATION
# --------------------------------------------------

_COMPONENT_DIR = os.path.dirname(os.path.abspath(__file__))

_BUILD_DIR = os.path.join(
    _COMPONENT_DIR,
    "dist",
)


# --------------------------------------------------
# REGISTER STREAMLIT CUSTOM COMPONENT
# --------------------------------------------------

if not os.path.isdir(_BUILD_DIR):
    raise RuntimeError(
        "Authentication component frontend has not been built. "
        "Run 'npm run build' inside frontend/auth_component."
    )


_auth_component = components.declare_component(
    "chat_with_your_data_auth",
    path=_BUILD_DIR,
)


# --------------------------------------------------
# AUTHENTICATION COMPONENT FUNCTION
# --------------------------------------------------

def auth_component(
    action,
    email=None,
    password=None,
    key=None,
):
    """
    Communicate with the browser-side authentication component.

    Supported actions:
        - login
        - check_session
        - logout

    Returns:
        Authentication result sent by the browser component,
        or None if no result is available yet.
    """

    supported_actions = {
        "login",
        "check_session",
        "logout",
    }

    if action not in supported_actions:
        raise ValueError(
            f"Unsupported authentication action: {action}"
        )

    if action == "login":
        if not email or not password:
            raise ValueError(
                "Email and password are required for login."
            )

    return _auth_component(
        action=action,
        email=email,
        password=password,
        key=key,
        default=None,
    )
