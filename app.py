
import streamlit as st

# --------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------

st.set_page_config(
    page_title="Chat With Your Data",
    page_icon="📊",
    layout="wide"
)

# --------------------------------
# 2. SIDEBAR NAVIGATION
# --------------------------------

st.sidebar.title("📊 Data Analyst")
st.sidebar.caption("AI-powered data analytics")

st.sidebar.divider()

page = st.sidebar.radio(
    "Navigation",
    [
        "Home",
        "Upload Dataset",
        "My Datasets",
        "AI Data Analyst",
        "Analytics"
    ]
)

st.sidebar.divider()
st.sidebar.caption("Chat With Your Data | v1.0")


# --------------------------------
# 3. HOME PAGE
# --------------------------------

if page == "Home":

    st.title("Chat With Your Data")
    st.subheader("Your personal AI Data Analyst")

    st.write(
        "Upload your datasets, ask questions in natural language, "
        "and discover insights without writing SQL manually."
    )

    st.divider()

    st.subheader("Dashboard Overview")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Total Datasets", "0")

    with col2:
        st.metric("Total Questions", "0")

    with col3:
        st.metric("Analyses Completed", "0")

    st.divider()

    st.subheader("Get Started")

    col1, col2 = st.columns(2)

    with col1:
        with st.container(border=True):
            st.subheader("📁 Upload Dataset")
            st.write(
                "Upload your CSV or Excel files "
                "to begin exploring your data."
            )

    with col2:
        with st.container(border=True):
            st.subheader("🤖 AI Data Analyst")
            st.write(
                "Ask questions about your data "
                "using natural language."
            )

    st.divider()

    st.subheader("Recent Datasets")
    st.info("You haven't uploaded any datasets yet.")


# --------------------------------
# 4. UPLOAD DATASET PAGE
# --------------------------------

elif page == "Upload Dataset":

    st.title("Upload Dataset")
    st.write("Upload a CSV or Excel file to get started.")

    uploaded_file = st.file_uploader(
        "Choose your dataset",
        type=["csv", "xlsx"]
    )

    if uploaded_file is not None:
        st.success(f"{uploaded_file.name} selected successfully!")
        st.info("Dataset processing will be implemented in our next phase.")


# --------------------------------
# 5. MY DATASETS PAGE
# --------------------------------

elif page == "My Datasets":

    st.title("My Datasets")

    st.info("Your uploaded datasets will appear here.")


# --------------------------------
# 6. AI DATA ANALYST PAGE
# --------------------------------

elif page == "AI Data Analyst":

    st.title("AI Data Analyst")

    st.write(
        "Ask questions about your datasets "
        "and receive analytical insights."
    )

    st.info("First, we need to upload a dataset and connect our AI model.")

    question = st.chat_input("Ask something about your data...")

    if question:
        st.write("Your question:", question)
        st.info("AI response functionality will be implemented later.")


# --------------------------------
# 7. ANALYTICS PAGE
# --------------------------------

elif page == "Analytics":

    st.title("Analytics Dashboard")

    st.info(
        "Your charts, visualizations and analytical "
        "summaries will appear here."
    )
