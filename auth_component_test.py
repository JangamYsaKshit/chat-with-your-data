
import streamlit as st

from frontend.auth_component import auth_component


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Authentication Component Test",
    page_icon="🔐",
    layout="centered",
)


# --------------------------------------------------
# PAGE HEADER
# --------------------------------------------------

st.title("🔐 Authentication Component Test")

st.write(
    "This page tests communication between Streamlit "
    "and the FastAPI authentication service."
)

st.info(
    "The first test checks whether the browser has an active "
    "persistent login session."
)


# --------------------------------------------------
# SESSION STATE INITIALIZATION
# --------------------------------------------------

if "run_session_check" not in st.session_state:
    st.session_state["run_session_check"] = False

if "auth_session_result" not in st.session_state:
    st.session_state["auth_session_result"] = None


# --------------------------------------------------
# BROWSER SESSION CHECK
# --------------------------------------------------

st.subheader("1. Check Browser Session")

if st.button(
    "Check Browser Session",
    key="check_browser_session",
):
    st.session_state["run_session_check"] = True
    st.session_state["auth_session_result"] = None


# --------------------------------------------------
# AUTHENTICATION COMPONENT
# --------------------------------------------------

if st.session_state["run_session_check"]:

    result = auth_component(
        action="check_session",
        key="auth_session_check",
    )

    if result is None:

        st.info("Waiting for the browser component...")

    elif result.get("action") == "check_session":

        st.session_state["run_session_check"] = False
        st.session_state["auth_session_result"] = result


# --------------------------------------------------
# DISPLAY AUTHENTICATION RESULT
# --------------------------------------------------

result = st.session_state["auth_session_result"]

if result is not None:

    if result.get("success"):

        st.success("Browser session is valid.")

        user = result.get("user", {})

        st.write("### User Information")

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


# --------------------------------------------------
# DEBUG INFORMATION
# --------------------------------------------------

with st.expander("Debug Information"):

    st.write("Session Check Running:",
             st.session_state["run_session_check"])

    st.write("Authentication Result:",
             st.session_state["auth_session_result"])
