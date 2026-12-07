
import streamlit as st

from frontend.auth_component import auth_component


st.set_page_config(
    page_title="Authentication Component Test",
    page_icon="🔐",
    layout="centered",
)

st.title("Authentication Component Test")

st.write(
    "This page tests communication between Streamlit "
    "and the FastAPI authentication service."
)

st.info(
    "The first test checks whether the browser has an active "
    "persistent login session."
)

if st.button("Check Browser Session"):
    st.session_state["run_session_check"] = True

if st.session_state.get("run_session_check", False):
    result = auth_component(
        action="check_session",
        key="auth_session_check",
    )

    if result is None:
        st.info("Waiting for the browser component...")

    elif result.get("action") == "check_session":
        st.session_state["run_session_check"] = False

        if result.get("success"):
            st.success("Browser session is valid.")

            user = result.get("user", {})

            st.write("**User ID:**", user.get("user_id"))
            st.write("**Username:**", user.get("username"))
            st.write("**Email:**", user.get("email"))

        else:
            st.warning(
                result.get(
                    "message",
                    "No valid browser session was found.",
                )
            )
