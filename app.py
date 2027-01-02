import csv
import io
import traceback
import hashlib
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st

from backend.dataset_storage import store_dataframe
from backend.dataset_retrieval import get_user_datasets
from backend.dataset_preview import preview_dataset
from backend.dataset_deletion import delete_dataset
from backend.dataset_analysis import analyze_dataset

from backend.chatbot.data_analyst import analyze_dataset_question
from backend.chatbot.visualization import prepare_visualization
from backend.chatbot.conversation_manager import (
    get_conversation_history,
    get_user_conversations,
    rename_conversation,
    clear_conversation
)

from backend.security.user_manager import register_user, change_user_password
from backend.security.session_manager import (
    initialize_session,
    logout_user,
    is_authenticated,
    get_current_user
)
from frontend.auth_component import auth_component


# =========================================================
# 1. APPLICATION CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Chat With Your Data",
    page_icon="📊",
    layout="wide"
)

MAX_FILE_SIZE_MB = 1024
MAX_ROWS = 100_000

SUPPORTED_EXTENSIONS = [".csv", ".xlsx"]

# =========================================================
# 1A. AUTHENTICATION AND USER SESSION
# =========================================================

# Initialize local Streamlit authentication state.
# Persistent cookie validation is performed by the browser component.
initialize_session()


# Clear password-change form fields after a successful update.
if st.session_state.pop("reset_password_form", False):
    for key in (
        "change_current_password",
        "change_new_password",
        "change_confirm_new_password",
    ):
        st.session_state.pop(key, None)


def start_auth_request(action, email=None, password=None):
    """Queue a browser-side authentication request and trigger a rerun."""
    request_id = int(st.session_state.get("_auth_request_counter", 0)) + 1

    st.session_state["_auth_request_counter"] = request_id

    st.session_state["_pending_auth_request"] = {
        "id": request_id,
        "action": action,
        "email": email,
        "password": password,
    }

    st.rerun()


# --------------------------------------------------
# INITIAL BROWSER SESSION CHECK
# --------------------------------------------------

# On a fresh Streamlit session, ask the browser to check its
# HTTP-only cookie with the FastAPI backend.
if (
    not st.session_state.get("_auth_bootstrap_complete", False)
    and not st.session_state.get("_pending_auth_request")
):
    request_id = int(st.session_state.get("_auth_request_counter", 0)) + 1

    st.session_state["_auth_request_counter"] = request_id

    st.session_state["_pending_auth_request"] = {
        "id": request_id,
        "action": "check_session",
        "email": None,
        "password": None,
    }


# --------------------------------------------------
# PROCESS BROWSER AUTHENTICATION REQUEST
# --------------------------------------------------

pending_auth_request = st.session_state.get("_pending_auth_request")

if pending_auth_request:
    pending_action = pending_auth_request["action"]

    auth_result = auth_component(
        action=pending_action,
        email=pending_auth_request.get("email"),
        password=pending_auth_request.get("password"),
        key=f"persistent_auth_{pending_auth_request['id']}",
    )

    if auth_result is None:
        if pending_action == "check_session":
            st.info("Checking your login session...")
        elif pending_action == "login":
            st.info("Signing in...")
        elif pending_action == "logout":
            st.info("Signing out...")

        st.stop()

    st.session_state.pop("_pending_auth_request", None)

    if not isinstance(auth_result, dict):
        if pending_action == "check_session":
            st.session_state["_auth_bootstrap_complete"] = True
            st.session_state["authenticated"] = False
            st.session_state["current_user"] = None
            st.session_state["_auth_error"] = (
                "The authentication service returned an unexpected response. "
                "Please try signing in again."
            )
            st.rerun()

        st.session_state["_auth_error"] = (
            "The authentication service returned an unexpected response."
        )
        st.rerun()

    # --------------------------------------------------
    # CHECK SESSION RESULT
    # --------------------------------------------------

    if pending_action == "check_session":
        st.session_state["_auth_bootstrap_complete"] = True

        if not auth_result.get("success"):
            # The API could not be reached or returned an error.
            st.session_state["authenticated"] = False
            st.session_state["current_user"] = None
            st.session_state["_auth_error"] = (
                "We couldn't verify your login session. "
                "Please check your connection and sign in again."
            )
        else:
            user = auth_result.get("user")
            authenticated = auth_result.get("authenticated", False)

            if (
                authenticated
                and isinstance(user, dict)
                and user.get("user_id")
            ):
                st.session_state["authenticated"] = True
                st.session_state["current_user"] = user
            else:
                st.session_state["authenticated"] = False
                st.session_state["current_user"] = None

        st.rerun()

    # --------------------------------------------------
    # LOGIN RESULT
    # --------------------------------------------------

    elif pending_action == "login":
        if not auth_result.get("success"):
            st.session_state["_auth_error"] = auth_result.get(
                "message",
                "Unable to sign in. Please check your credentials.",
            )
            st.session_state.pop("login_password", None)
            st.rerun()

        user = auth_result.get("user")

        if not isinstance(user, dict) or not user.get("user_id"):
            st.session_state["_auth_error"] = (
                "Login succeeded, but the server did not return valid "
                "user information."
            )
            st.rerun()

        # FastAPI has set the HTTP-only cookie in the browser.
        st.session_state["authenticated"] = True
        st.session_state["current_user"] = user
        st.session_state["_auth_bootstrap_complete"] = True

        st.session_state.pop("login_email", None)
        st.session_state.pop("login_password", None)

        st.rerun()

    # --------------------------------------------------
    # LOGOUT RESULT
    # --------------------------------------------------

    elif pending_action == "logout":
        if not auth_result.get("success"):
            st.session_state["_auth_error"] = auth_result.get(
                "message",
                "Unable to log out. Please try again.",
            )
            st.rerun()

        # FastAPI revoked the database session and cleared the cookie.
        st.session_state["authenticated"] = False
        st.session_state["current_user"] = None
        st.session_state["_auth_bootstrap_complete"] = True
        st.session_state["clear_user_session_on_next_run"] = True

        st.rerun()


# --------------------------------------------------
# AUTHENTICATION PAGE
# --------------------------------------------------

def display_authentication_page():
    """Display login and registration forms for signed-out users."""

    st.title("📊 Chat With Your Data")
    st.subheader("Welcome")
    st.write("Sign in to access your datasets and AI Data Analyst.")

    auth_error = st.session_state.pop("_auth_error", None)

    if auth_error:
        st.error(auth_error)

    login_tab, register_tab = st.tabs(["Login", "Create Account"])

    # LOGIN FORM
    with login_tab:
        with st.form("login_form"):
            login_email = st.text_input(
                "Email address",
                key="login_email",
            )
            login_password = st.text_input(
                "Password",
                type="password",
                key="login_password",
            )
            login_submitted = st.form_submit_button(
                "Login",
                type="primary",
                use_container_width=True,
            )

        if login_submitted:
            if not login_email.strip() or not login_password:
                st.error("Please enter your email address and password.")
            else:
                start_auth_request(
                    action="login",
                    email=login_email.strip(),
                    password=login_password,
                )

    # REGISTRATION FORM
    with register_tab:
        with st.form("registration_form"):
            registration_username = st.text_input(
                "Username",
                max_chars=100,
                key="registration_username",
            )
            registration_email = st.text_input(
                "Email address",
                max_chars=255,
                key="registration_email",
            )
            registration_password = st.text_input(
                "Password",
                type="password",
                key="registration_password",
            )
            registration_password_confirm = st.text_input(
                "Confirm password",
                type="password",
                key="registration_password_confirm",
            )
            registration_submitted = st.form_submit_button(
                "Create Account",
                type="primary",
                use_container_width=True,
            )

        if registration_submitted:
            if registration_password != registration_password_confirm:
                st.error("The passwords do not match.")
            else:
                success, message = register_user(
                    registration_username,
                    registration_email,
                    registration_password,
                )

                if success:
                    st.success(
                        "Your account has been created. "
                        "Please use the Login tab to sign in."
                    )
                else:
                    st.error(message)


# --------------------------------------------------
# AUTHENTICATION GATE
# --------------------------------------------------

if not is_authenticated():
    display_authentication_page()
    st.stop()


current_user = get_current_user()

if not current_user or not current_user.get("user_id"):
    logout_user()
    st.error("Your session is invalid. Please sign in again.")
    st.stop()


CURRENT_USER_ID = int(current_user["user_id"])


# =========================================================
# 2. HELPER FUNCTIONS
# =========================================================

def format_file_size(size_bytes):
    """Convert file size into a readable format."""

    if size_bytes is None:
        return "Unknown"

    size_bytes = int(size_bytes)

    if size_bytes < 1024:
        return f"{size_bytes} Bytes"

    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.2f} KB"

    return f"{size_bytes / (1024 * 1024):.2f} MB"


def format_upload_date(upload_date):
    """Format database upload timestamps safely."""

    if upload_date is None:
        return "Unknown"

    try:
        upload_date = pd.to_datetime(upload_date)
        return upload_date.strftime("%d %B %Y, %I:%M %p")

    except (ValueError, TypeError):
        return str(upload_date)


def get_csv_headers(uploaded_file):
    """Read original CSV headers before Pandas processes them."""

    for encoding in ["utf-8-sig", "cp1252"]:

        uploaded_file.seek(0)
        text_stream = None

        try:
            text_stream = io.TextIOWrapper(
                uploaded_file,
                encoding=encoding,
                newline=""
            )

            headers = next(csv.reader(text_stream), None)

            text_stream.detach()
            uploaded_file.seek(0)

            return headers

        except UnicodeDecodeError:

            if text_stream is not None:
                try:
                    text_stream.detach()
                except Exception:
                    pass

            uploaded_file.seek(0)

    raise ValueError("Unable to read the CSV headers.")


def get_excel_headers(uploaded_file):
    """Read original Excel headers."""

    uploaded_file.seek(0)

    header_df = pd.read_excel(
        uploaded_file,
        header=None,
        nrows=1,
        engine="openpyxl"
    )

    uploaded_file.seek(0)

    if header_df.empty:
        return None

    return header_df.iloc[0].tolist()


def validate_headers(headers):
    """Validate missing and duplicate column names."""

    if headers is None or len(headers) == 0:
        raise ValueError(
            "The dataset does not contain column names."
        )

    for header in headers:

        if header is None or str(header).strip() == "":
            raise ValueError(
                "The dataset contains missing or blank column names. "
                "Please provide a name for every column."
            )

    normalized_headers = [
        str(header).strip()
        for header in headers
    ]

    duplicate_headers = [
        name
        for name, count in Counter(normalized_headers).items()
        if count > 1
    ]

    if duplicate_headers:
        raise ValueError(
            "The dataset contains duplicate column names: "
            + ", ".join(duplicate_headers)
            + ". Please rename the duplicate columns."
        )


def load_dataset(uploaded_file, file_extension):
    """Read CSV or Excel files after checking original headers."""

    uploaded_file.seek(0)

    if file_extension == ".csv":

        headers = get_csv_headers(uploaded_file)
        validate_headers(headers)

        uploaded_file.seek(0)

        try:
            df = pd.read_csv(
                uploaded_file,
                low_memory=False
            )

        except UnicodeDecodeError:

            uploaded_file.seek(0)

            df = pd.read_csv(
                uploaded_file,
                encoding="cp1252",
                low_memory=False
            )

    elif file_extension == ".xlsx":

        headers = get_excel_headers(uploaded_file)
        validate_headers(headers)

        uploaded_file.seek(0)

        df = pd.read_excel(
            uploaded_file,
            engine="openpyxl"
        )

    else:
        raise ValueError(
            "Unsupported file format. Please upload a CSV or XLSX file."
        )

    return df


def validate_dataset(df):
    """Validate the loaded DataFrame."""

    if df.empty:
        raise ValueError(
            "The uploaded dataset is empty or contains no data rows."
        )

    if len(df.columns) == 0:
        raise ValueError(
            "The dataset does not contain any columns."
        )

    if len(df) > MAX_ROWS:
        raise ValueError(
            f"The dataset contains {len(df):,} rows. "
            f"The maximum allowed is {MAX_ROWS:,} rows."
        )

    if df.columns.duplicated().any():
        raise ValueError(
            "The dataset contains duplicate column names. "
            "Please rename the duplicate columns."
        )


def load_user_datasets():
    """Retrieve datasets belonging to the current development user."""

    try:
        return get_user_datasets(CURRENT_USER_ID)

    except Exception as error:
        st.error(
            "Unable to retrieve datasets from MySQL. "
            "Please check your database connection."
        )

        print(f"Dataset retrieval error: {error}")

        return None


def display_dataset_quality(df):
    """Display dataset quality information."""

    st.divider()
    st.subheader("Column Information")

    column_info = pd.DataFrame({
        "Column Name": df.columns,
        "Data Type": df.dtypes.astype(str).values,
        "Non-Null Values": df.notna().sum().values,
        "Missing Values": df.isna().sum().values,
        "Unique Values": [
            df[column].nunique()
            for column in df.columns
        ]
    })

    st.dataframe(
        column_info,
        use_container_width=True
    )

    st.divider()
    st.subheader("Data Quality Analysis")

    total_missing = int(df.isna().sum().sum())
    duplicate_rows = int(df.duplicated().sum())

    empty_columns = [
        column
        for column in df.columns
        if df[column].isna().all()
    ]

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Missing Values", total_missing)

    with col2:
        st.metric("Duplicate Rows", duplicate_rows)

    with col3:
        st.metric("Empty Columns", len(empty_columns))

    if total_missing > 0:

        st.warning(
            "Missing values were detected in your dataset."
        )

        missing_info = df.isna().sum()
        missing_info = missing_info[missing_info > 0]

        st.dataframe(
            missing_info.rename("Missing Values"),
            use_container_width=True
        )

    else:
        st.success("No missing values detected.")

    if duplicate_rows > 0:
        st.warning(f"{duplicate_rows} duplicate rows detected.")
    else:
        st.success("No duplicate rows detected.")

    if empty_columns:
        st.warning(
            "Completely empty columns: "
            + ", ".join(map(str, empty_columns))
        )


def display_query_results(
    query_results,
    show_chart=True,
    chart_key=None,
    visualization_metadata=None
):
    """Display query results and restore saved chart types when available."""

    if not isinstance(query_results, dict):
        return

    if query_results.get("success") is False:
        message = query_results.get("message")
        if message:
            st.warning(message)
        return

    result_columns = query_results.get("columns") or []
    result_rows = query_results.get("rows") or []

    if not result_columns or not result_rows:
        return

    try:
        if isinstance(result_rows[0], dict):
            results_df = pd.DataFrame(result_rows)
            results_df = results_df.reindex(columns=result_columns)
        else:
            results_df = pd.DataFrame(result_rows, columns=result_columns)

        if results_df.empty:
            return

        st.subheader("Query Results")
        st.dataframe(
            results_df,
            use_container_width=True,
            hide_index=True
        )

        # A chart can be created from a single numeric column by using the
        # result-row position as the X-axis (for example, top-10 values).
        if not show_chart or len(results_df.columns) < 1:
            return

        # Restore the saved chart type when metadata is available.
        chart_type = None
        if isinstance(visualization_metadata, dict):
            stored_chart_type = visualization_metadata.get("chart_type")
            if isinstance(stored_chart_type, str) and stored_chart_type.strip():
                chart_type = stored_chart_type.strip().lower()

        if chart_type:
            visualization = prepare_visualization(
                query_results,
                f"Create a {chart_type} chart"
            )

            if isinstance(visualization, dict):
                figure = visualization.get("figure")
                restored_chart_type = visualization.get("chart_type") or chart_type

                if figure is not None:
                    st.divider()
                    st.subheader("Data Visualization")
                    st.caption(
                        f"Chart type: {str(restored_chart_type).title()}"
                    )
                    st.plotly_chart(
                        figure,
                        use_container_width=True,
                        key=chart_key or "query_results_chart"
                    )
            return

        # Preserve the existing automatic fallback behavior for older
        # messages that were saved before visualization metadata existed.
        import plotly.express as px

        chart_df = results_df.copy()
        numeric_columns = []

        for column in chart_df.columns:
            converted = pd.to_numeric(chart_df[column], errors="coerce")
            if converted.notna().any():
                chart_df[column] = converted
                numeric_columns.append(column)

        categorical_columns = [
            column for column in chart_df.columns
            if column not in numeric_columns
        ]

        figure = None

        # Typical grouped result: category + numeric measure.
        if categorical_columns and numeric_columns:
            x_column = categorical_columns[0]
            y_column = numeric_columns[0]
            plot_df = chart_df.dropna(subset=[x_column, y_column])

            if not plot_df.empty:
                figure = px.bar(
                    plot_df,
                    x=x_column,
                    y=y_column,
                    title=f"{y_column} by {x_column}",
                    text_auto=True
                )

        # Aggregate result with one row and multiple numeric metrics.
        elif len(chart_df) == 1 and len(numeric_columns) >= 2:
            metric_df = chart_df[numeric_columns].iloc[0].reset_index()
            metric_df.columns = ["Metric", "Value"]
            figure = px.bar(
                metric_df,
                x="Metric",
                y="Value",
                title="Summary of Query Results",
                text_auto=True
            )

        # Multiple numeric rows: use the first numeric measure by row.
        elif len(numeric_columns) >= 1 and len(chart_df) > 1:
            y_column = numeric_columns[0]
            plot_df = chart_df[[y_column]].copy()
            plot_df[y_column] = pd.to_numeric(
                plot_df[y_column], errors="coerce"
            )
            plot_df = plot_df.dropna(subset=[y_column]).reset_index(drop=True)
            if not plot_df.empty:
                plot_df.insert(0, "Rank", range(1, len(plot_df) + 1))
                figure = px.bar(
                    plot_df,
                    x="Rank",
                    y=y_column,
                    title=f"{y_column} by Rank",
                    text_auto=True
                )
                figure.update_xaxes(title="Rank")

        if figure is not None:
            figure.update_layout(template="plotly_white")
            st.divider()
            st.subheader("Data Visualization")
            st.plotly_chart(
                figure,
                use_container_width=True,
                key=chart_key or "query_results_chart"
            )

    except Exception as error:
        st.warning(
            f"Query results were loaded, but a chart could not be created: {error}"
        )



# =========================================================
# 3. SIDEBAR NAVIGATION
# =========================================================

st.sidebar.title("📊 Chat With Your Data")
st.sidebar.caption("AI Data Analyst")
st.sidebar.caption(f"Signed in as **{current_user['username']}**")

with st.sidebar.expander("🔐 Change Password"):
    with st.form("change_password_form"):
        current_password = st.text_input(
            "Current password",
            type="password",
            key="change_current_password"
        )
        new_password = st.text_input(
            "New password",
            type="password",
            key="change_new_password"
        )
        confirm_new_password = st.text_input(
            "Confirm new password",
            type="password",
            key="change_confirm_new_password"
        )
        change_password_submitted = st.form_submit_button(
            "Update Password",
            use_container_width=True
        )

    if change_password_submitted:
        if not current_password or not new_password or not confirm_new_password:
            st.sidebar.error("Please complete all password fields.")
        elif new_password != confirm_new_password:
            st.sidebar.error("The new passwords do not match.")
        elif current_password == new_password:
            st.sidebar.error("Your new password must be different from your current password.")
        else:
            try:
                success, message = change_user_password(
                    user_id=CURRENT_USER_ID,
                    current_password=current_password,
                    new_password=new_password
                )

                if success:
                    st.session_state["reset_password_form"] = True
                    st.session_state["password_change_success"] = message
                    st.rerun()
                else:
                    st.sidebar.error(message)

            except Exception as error:
                st.sidebar.error("Unable to update your password. Please try again.")
                print(f"Password change error: {error}")

if "password_change_success" in st.session_state:
    st.sidebar.success(st.session_state.pop("password_change_success"))

if st.sidebar.button("Logout", use_container_width=True):
    start_auth_request(action="logout")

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

st.sidebar.info(
    "Upload your dataset and explore your data with AI."
)


# =========================================================
# 4. HOME PAGE
# =========================================================

if page == "Home":

    st.title("📊 Chat With Your Data")

    st.write(
        "Welcome to your AI-powered data analysis platform."
    )

    st.write(
        "Upload datasets, explore data quality, "
        "and interact with your data using natural language."
    )

    st.divider()

    datasets = load_user_datasets()

    if datasets is not None:

        total_datasets = len(datasets)

        total_rows = sum(
            int(dataset["total_rows"] or 0)
            for dataset in datasets
        )

        total_columns = sum(
            int(dataset["total_columns"] or 0)
            for dataset in datasets
        )

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Uploaded Datasets", total_datasets)

        with col2:
            st.metric("Total Rows", f"{total_rows:,}")

        with col3:
            st.metric("Total Columns", total_columns)

    st.divider()

    st.subheader("Getting Started")

    st.write("1. Upload a CSV or Excel dataset.")
    st.write("2. Preview and validate your dataset.")
    st.write("3. Explore your stored datasets.")
    st.write("4. Ask questions using the AI Data Analyst.")


# =========================================================
# 5. UPLOAD DATASET PAGE
# =========================================================

elif page == "Upload Dataset":

    st.title("📁 Upload Dataset")

    st.write(
        "Upload your CSV or Excel file to begin analyzing your data."
    )

    uploaded_file = st.file_uploader(
        "Choose your dataset",
        type=["csv", "xlsx"],
        accept_multiple_files=False,
        key="dataset_uploader"
    )

    if uploaded_file is not None:

        st.divider()

        file_name = uploaded_file.name
        file_extension = Path(file_name).suffix.lower()

        file_size_mb = uploaded_file.size / (1024 * 1024)

        st.write(f"**File name:** {file_name}")
        st.write(f"**File size:** {format_file_size(uploaded_file.size)}")

        try:

            if file_size_mb > MAX_FILE_SIZE_MB:
                raise ValueError(
                    f"File size exceeds the maximum limit "
                    f"of {MAX_FILE_SIZE_MB} MB."
                )

            if file_extension not in SUPPORTED_EXTENSIONS:
                raise ValueError(
                    "Unsupported file format. "
                    "Please upload a CSV or XLSX file."
                )

            df = load_dataset(
                uploaded_file,
                file_extension
            )

            validate_dataset(df)

            st.success("Dataset loaded and validated successfully!")

            st.divider()
            st.subheader("Dataset Overview")

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric("Total Rows", f"{len(df):,}")

            with col2:
                st.metric("Total Columns", len(df.columns))

            with col3:
                st.metric("File Size", format_file_size(uploaded_file.size))

            with col4:
                st.metric(
                    "Duplicate Rows",
                    int(df.duplicated().sum())
                )

            st.divider()
            st.subheader("Dataset Preview")

            preview_rows = st.slider(
                "Select number of rows to preview",
                min_value=1,
                max_value=min(50, len(df)),
                value=min(10, len(df))
            )

            st.dataframe(
                df.head(preview_rows),
                use_container_width=True
            )

            display_dataset_quality(df)

            st.divider()
            st.subheader("Save Dataset")

            st.info(
                "Your dataset is currently loaded for preview. "
                "Click below to permanently store it in MySQL."
            )

            if st.button(
                "Save Dataset to MySQL",
                type="primary",
                key="save_dataset_button"
            ):

                try:

                    result = store_dataframe(
                        df=df,
                        user_id=CURRENT_USER_ID,
                        original_filename=file_name,
                        file_size_bytes=uploaded_file.size
                    )

                    st.success(
                        "Dataset successfully saved in MySQL!"
                    )

                    st.write(
                        "**Dataset ID:**",
                        result["dataset_id"]
                    )

                    st.write(
                        "**SQL Table:**",
                        result["table_name"]
                    )

                    st.write(
                        "**Dataset Name:**",
                        result["dataset_name"]
                    )

                    st.info(
                        "You can now find this dataset "
                        "in the My Datasets page."
                    )

                except Exception as error:

                    st.error(
                        "Unable to save the dataset to MySQL."
                    )

                    print(f"Dataset storage error: {error}")

        except pd.errors.EmptyDataError:

            st.error(
                "The uploaded CSV file is empty or does not "
                "contain column names and data."
            )

        except pd.errors.ParserError:

            st.error(
                "Unable to read the CSV file. "
                "Please check its format and structure."
            )

        except (ValueError, TypeError) as error:

            st.error(f"Dataset validation failed: {error}")

        except Exception as error:

            st.error(
                "Unable to process this file. "
                "Please check that it is a valid CSV or Excel file."
            )

            print(f"Dataset processing error: {error}")


# =========================================================
# 6. MY DATASETS PAGE
# =========================================================

elif page == "My Datasets":

    st.title("🗂️ My Datasets")

    datasets = load_user_datasets()

    if datasets is None:
        st.stop()

    if not datasets:

        st.info(
            "No datasets found. "
            "Go to Upload Dataset to upload your first dataset."
        )

    else:

        st.success(
            f"You have {len(datasets)} stored dataset(s) in MySQL."
        )

        st.divider()
        st.subheader("Your Stored Datasets")

        for dataset in datasets:

            with st.expander(
                f"{dataset['dataset_name']} "
                f"(ID: {dataset['dataset_id']})"
            ):

                col1, col2, col3 = st.columns(3)

                with col1:
                    st.metric(
                        "Total Rows",
                        f"{int(dataset['total_rows'] or 0):,}"
                    )

                with col2:
                    st.metric(
                        "Total Columns",
                        int(dataset["total_columns"] or 0)
                    )

                with col3:
                    st.metric(
                        "File Type",
                        str(dataset["file_type"]).upper()
                    )

                st.divider()

                col1, col2 = st.columns(2)

                with col1:
                    st.write(
                        "**Original File:**",
                        dataset["original_filename"]
                    )

                    st.write(
                        "**File Size:**",
                        format_file_size(dataset.get("file_size_bytes"))
                    )

                with col2:
                    st.write(
                        "**Uploaded On:**",
                        format_upload_date(dataset.get("created_at"))
                    )

                    st.write(
                        "**SQL Table:**",
                        dataset["table_name"]
                    )

        st.divider()
        st.subheader("Preview Dataset")

        selected_dataset = st.selectbox(
            "Select a dataset",
            options=datasets,
            format_func=lambda dataset: (
                f"{dataset['dataset_name']} "
                f"(ID: {dataset['dataset_id']})"
            ),
            key="selected_dataset"
        )

        preview_limit = st.selectbox(
            "Number of rows to preview",
            options=[10, 25, 50, 100],
            index=0,
            key="dataset_preview_limit"
        )

        if st.button(
            "Load Dataset Preview",
            type="primary"
        ):

            try:

                result = preview_dataset(
                    dataset_id=selected_dataset["dataset_id"],
                    user_id=CURRENT_USER_ID,
                    limit=preview_limit
                )

                preview_df = pd.DataFrame(
                    result["data"],
                    columns=result["columns"]
                )

                st.success(
                    f"Preview loaded: "
                    f"{result['total_rows_returned']} row(s)."
                )

                st.caption(
                    f"Stored dataset contains "
                    f"{int(selected_dataset['total_rows'] or 0):,} rows. "
                    f"This preview displays up to {preview_limit} rows."
                )

                st.dataframe(
                    preview_df,
                    use_container_width=True
                )

            except Exception as error:

                st.error(
                    "Unable to load this dataset preview."
                )

                print(f"Dataset preview error: {error}")

        st.divider()
        st.subheader("Delete Dataset")

        st.warning(
            "Deleting a dataset permanently removes its SQL table "
            "and associated metadata."
        )

        confirm_delete = st.checkbox(
            "I understand that this action cannot be easily undone.",
            key="confirm_dataset_deletion"
        )

        if st.button(
            "Delete Selected Dataset",
            type="secondary",
            disabled=not confirm_delete
        ):

            try:

                result = delete_dataset(
                    dataset_id=selected_dataset["dataset_id"],
                    user_id=CURRENT_USER_ID
                )

                st.session_state["dataset_delete_message"] = (
                    result["message"]
                )

                st.session_state["confirm_dataset_deletion"] = False

                st.rerun()

            except Exception as error:

                st.error(
                    "Unable to delete the selected dataset."
                )

                print(f"Dataset deletion error: {error}")

        if "dataset_delete_message" in st.session_state:

            st.success(
                st.session_state.pop("dataset_delete_message")
            )


# =========================================================
# 7. AI DATA ANALYST PAGE
# =========================================================

elif page == "AI Data Analyst":

    st.title("🤖 AI Data Analyst")

    st.write(
        "Ask questions about your uploaded dataset using natural language. "
        "The AI will generate SQL, execute it, and explain the results."
    )

    datasets = load_user_datasets()

    if datasets is None:
        st.stop()

    if not datasets:
        st.warning(
            "Please upload a dataset before using the AI Data Analyst."
        )
        st.stop()

    selected_dataset = st.selectbox(
        "Select a dataset for analysis",
        options=datasets,
        format_func=lambda dataset: (
            f"{dataset['dataset_name']} "
            f"(ID: {dataset['dataset_id']})"
        ),
        key="ai_selected_dataset"
    )

    selected_dataset_id = int(selected_dataset["dataset_id"])

    st.write(f"**Selected dataset:** {selected_dataset['dataset_name']}")

    # -----------------------------------------------------
    # CONVERSATION SESSION STATE
    # -----------------------------------------------------

    previous_dataset_id = st.session_state.get(
        "ai_active_dataset_id"
    )

    if previous_dataset_id != selected_dataset_id:

        st.session_state["ai_active_dataset_id"] = selected_dataset_id
        st.session_state["ai_active_conversation_id"] = None

        st.session_state.pop("confirm_conversation_deletion", None)

    if "ai_active_conversation_id" not in st.session_state:
        st.session_state["ai_active_conversation_id"] = None

    # -----------------------------------------------------
    # DISPLAY FLASH MESSAGES
    # -----------------------------------------------------

    for message_key in [
        "conversation_rename_message",
        "conversation_delete_message"
    ]:

        if message_key in st.session_state:

            st.success(st.session_state.pop(message_key))

    # -----------------------------------------------------
    # LOAD CONVERSATIONS FOR SELECTED DATASET
    # -----------------------------------------------------

    try:

        conversations = get_user_conversations(
            user_id=CURRENT_USER_ID,
            dataset_id=selected_dataset_id
        )

    except Exception as error:

        st.error("Unable to retrieve your previous conversations.")
        st.exception(error)
        st.stop()

    conversation_lookup = {
        int(conversation["conversation_id"]): conversation
        for conversation in conversations
    }

    available_conversation_ids = list(conversation_lookup.keys())

    active_conversation_id = st.session_state.get(
        "ai_active_conversation_id"
    )

    # Check that the active conversation belongs to this dataset.
    if active_conversation_id not in available_conversation_ids:
        active_conversation_id = None

        st.session_state["ai_active_conversation_id"] = None

    # -----------------------------------------------------
    # CONVERSATION HISTORY CONTROLS
    # -----------------------------------------------------

    st.divider()
    st.subheader("Conversation History")

    col1, col2 = st.columns([1, 3])

    with col1:

        if st.button(
            "＋ New Chat",
            type="primary",
            use_container_width=True,
            key="new_chat_button"
        ):

            st.session_state["ai_active_conversation_id"] = None

            st.session_state.pop(
                "confirm_conversation_deletion",
                None
            )

            st.rerun()

    with col2:

        if conversations:

            selector_options = [None] + available_conversation_ids

            selected_conversation_id = st.selectbox(
                "Open a previous conversation",
                options=selector_options,
                index=(
                    selector_options.index(active_conversation_id)
                    if active_conversation_id in selector_options
                    else 0
                ),
                format_func=lambda conversation_id: (
                    "Start a new conversation"
                    if conversation_id is None
                    else (
                        conversation_lookup[conversation_id]["title"]
                        or f"Conversation {conversation_id}"
                    )
                ),
                key=(
                    f"ai_conversation_selector_{selected_dataset_id}_"
                    f"{active_conversation_id if active_conversation_id is not None else 'new'}"
                )
            )

            if selected_conversation_id != active_conversation_id:

                st.session_state["ai_active_conversation_id"] = (
                    selected_conversation_id
                )

                st.rerun()

        else:

            st.info(
                "No previous conversations for this dataset. "
                "Ask your first question below to start a conversation."
            )

    # -----------------------------------------------------
    # RENAME AND DELETE CONVERSATION
    # -----------------------------------------------------

    conversation_id = st.session_state.get(
        "ai_active_conversation_id"
    )

    if conversation_id is not None:

        active_conversation = conversation_lookup.get(
            int(conversation_id)
        )

        if active_conversation:

            st.divider()
            st.subheader("Manage Conversation")

            current_title = active_conversation["title"] or (
                f"Conversation {conversation_id}"
            )

            # RENAME CONVERSATION

            with st.expander("✏️ Rename Conversation"):

                with st.form(
                    key=f"rename_conversation_form_{conversation_id}"
                ):

                    new_title = st.text_input(
                        "Conversation title",
                        value=current_title,
                        max_chars=255
                    )

                    rename_submitted = st.form_submit_button(
                        "Save New Title",
                        type="primary"
                    )

                    if rename_submitted:

                        try:

                            rename_conversation(
                                conversation_id=int(conversation_id),
                                user_id=CURRENT_USER_ID,
                                new_title=new_title
                            )

                            st.session_state["conversation_rename_message"] = (
                                "Conversation renamed successfully."
                            )

                            st.rerun()

                        except ValueError as error:

                            st.error(str(error))

                        except Exception as error:

                            st.error(
                                "Unable to rename this conversation."
                            )

                            st.exception(error)

                            print(
                                f"Conversation rename error: {error}"
                            )

            # DELETE CONVERSATION

            with st.expander("🗑️ Delete Conversation"):

                st.warning(
                    "Deleting this conversation permanently removes "
                    "its saved messages. This action cannot be undone."
                )

                confirm_conversation_delete = st.checkbox(
                    "I understand and want to delete this conversation.",
                    key="confirm_conversation_deletion"
                )

                if st.button(
                    "Delete Conversation",
                    type="secondary",
                    disabled=not confirm_conversation_delete,
                    key=f"delete_conversation_button_{conversation_id}"
                ):

                    try:

                        clear_conversation(
                            conversation_id=int(conversation_id),
                            user_id=CURRENT_USER_ID
                        )

                        st.session_state["ai_active_conversation_id"] = None

                        st.session_state.pop(
                            "confirm_conversation_deletion",
                            None
                        )

                        st.session_state["conversation_delete_message"] = (
                            "Conversation deleted successfully."
                        )

                        st.rerun()

                    except ValueError as error:

                        st.error(str(error))

                    except Exception as error:

                        st.error(
                            "Unable to delete this conversation."
                        )

                        st.exception(error)

                        print(
                            f"Conversation deletion error: {error}"
                        )

    # -----------------------------------------------------
    # ACTIVE CONVERSATION
    # -----------------------------------------------------

    conversation_id = st.session_state.get(
        "ai_active_conversation_id"
    )

    if conversation_id is None:

        st.caption("New conversation")

    else:

        active_conversation = conversation_lookup.get(
            int(conversation_id)
        )

        if active_conversation:

            st.caption(
                f"Current conversation: {active_conversation['title']}"
            )

    st.divider()
    st.subheader("Chat with your dataset")

    # -----------------------------------------------------
    # RESTORE MESSAGES FROM MYSQL
    # -----------------------------------------------------

    if conversation_id is not None:

        try:

            conversation_history = get_conversation_history(
                conversation_id=int(conversation_id),
                user_id=CURRENT_USER_ID,
                dataset_id=selected_dataset_id
            )

            for message_index, message in enumerate(conversation_history):

                with st.chat_message(message["role"]):

                    st.markdown(message["content"])

                    generated_sql = message.get("generated_sql")

                    if generated_sql:
                        with st.expander("View generated SQL"):
                            st.code(generated_sql, language="sql")

                    # Restore persisted query tables and charts when a
                    # conversation is reopened or the page is rerun.
                    saved_query_results = message.get("query_results")
                    saved_visualization_metadata = message.get(
                        "visualization_metadata"
                    )

                    if saved_query_results:
                        display_query_results(
                            saved_query_results,
                            visualization_metadata=saved_visualization_metadata,
                            chart_key=(
                                f"history_chart_{conversation_id}_{message_index}"
                            )
                        )

        except Exception as error:

            st.error(
                "Unable to load this conversation. "
                "Start a new conversation and try again."
            )

            st.exception(error)

            print(f"Conversation history error: {error}")

            st.session_state["ai_active_conversation_id"] = None
            st.stop()

    # -----------------------------------------------------
    # USER QUESTION
    # -----------------------------------------------------

    user_question = st.chat_input(
        "Ask a question about your dataset..."
    )

    if user_question:

        with st.chat_message("user"):
            st.markdown(user_question)

        try:

            with st.chat_message("assistant"):

                with st.spinner("Analyzing your question..."):

                    response = analyze_dataset_question(
                        dataset_id=selected_dataset_id,
                        user_id=CURRENT_USER_ID,
                        user_question=user_question,
                        conversation_id=conversation_id
                    )

                returned_conversation_id = response.get(
                    "conversation_id"
                )

                if returned_conversation_id is not None:

                    returned_conversation_id = int(
                        returned_conversation_id
                    )

                    st.session_state["ai_active_conversation_id"] = (
                        returned_conversation_id
                    )

                answer = response.get("answer")

                if answer:
                    st.markdown(answer)

                else:
                    st.warning(
                        response.get(
                            "message",
                            "The AI could not generate an answer for this question."
                        )
                    )

                # Display the Plotly visualization returned by the backend.
                visualization = response.get("visualization")
                chart_displayed = False

                if isinstance(visualization, dict):
                    chart_figure = visualization.get("figure")
                    chart_type = visualization.get("chart_type")

                    if chart_figure is not None:
                        st.divider()
                        st.subheader("Data Visualization")

                        if chart_type:
                            st.caption(f"Chart type: {str(chart_type).title()}")

                        question_key = hashlib.sha256(
                            user_question.encode("utf-8")
                        ).hexdigest()[:12]
                        st.plotly_chart(
                            chart_figure,
                            use_container_width=True,
                            key=(
                                f"live_chart_{selected_dataset_id}_"
                                f"{returned_conversation_id or 'new'}_"
                                f"{question_key}"
                            )
                        )
                        chart_displayed = True

                # Display generated SQL.
                generated_sql = response.get("sql")

                if generated_sql:

                    with st.expander("View generated SQL"):
                        st.code(generated_sql, language="sql")

                # Display query results using the same renderer used for
                # restored conversation history.
                query_results = response.get("results")
                if isinstance(query_results, dict):
                    display_query_results(
                        query_results,
                        show_chart=not chart_displayed
                    )

                if response.get("success") is False and not answer:

                    st.info(
                        "You can rephrase your question and try again."
                    )

                # Refresh to update the conversation selector.
                #st.rerun()

        except Exception as error:

            st.error(
                "AI Data Analyst encountered an error."
            )

            st.exception(error)

            print("AI Data Analyst error:")
            traceback.print_exc()

    st.caption(
        "Conversation messages, generated SQL, and query results are saved "
        "in MySQL. Previous query tables and charts are restored when you "
        "reopen a conversation."
    )


# =========================================================
# 8. ANALYTICS PAGE
# =========================================================

elif page == "Analytics":

    st.title("📈 Analytics")

    st.write(
        "Explore detailed statistics and data quality "
        "information for your stored datasets."
    )

    datasets = load_user_datasets()

    if datasets is None:
        st.stop()

    if datasets:

        selected_dataset = st.selectbox(
            "Select a dataset",
            options=datasets,
            format_func=lambda dataset: (
                f"{dataset['dataset_name']} "
                f"(ID: {dataset['dataset_id']})"
            ),
            key="analytics_selected_dataset"
        )

        try:

            result = analyze_dataset(
                dataset_id=selected_dataset["dataset_id"],
                user_id=CURRENT_USER_ID
            )

            overview = result["overview"]
            columns = result["columns"]

            # DATASET OVERVIEW

            st.divider()
            st.subheader("Dataset Overview")

            total_missing = sum(
                int(column["missing_values"])
                for column in columns
            )

            total_unique_values = sum(
                int(column["unique_values"])
                for column in columns
            )

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric(
                    "Total Rows",
                    f"{overview['actual_rows']:,}"
                )

            with col2:
                st.metric(
                    "Total Columns",
                    overview["total_columns"]
                )

            with col3:
                st.metric(
                    "Missing Values",
                    f"{total_missing:,}"
                )

            with col4:
                st.metric(
                    "Unique Column Values",
                    f"{total_unique_values:,}"
                )

            if overview["row_count_matches"]:

                st.success(
                    "Database row count matches stored metadata."
                )

            else:

                st.warning(
                    "The actual database row count does not "
                    "match the stored metadata."
                )

                st.write(
                    f"Stored rows: {overview['stored_rows']:,}"
                )

                st.write(
                    f"Actual rows: {overview['actual_rows']:,}"
                )

            # COLUMN QUALITY

            st.divider()
            st.subheader("Column Quality Analysis")

            column_quality = pd.DataFrame([
                {
                    "Column Name": column["column_name"],
                    "Data Type": column["data_type"],
                    "Missing Values": column["missing_values"],
                    "Unique Values": column["unique_values"]
                }
                for column in columns
            ])

            st.dataframe(
                column_quality,
                use_container_width=True,
                hide_index=True
            )

            # NUMERICAL ANALYSIS

            st.divider()
            st.subheader("Numerical Data Analysis")

            numerical_columns = [
                column
                for column in columns
                if "numerical_statistics" in column
            ]

            if numerical_columns:

                numerical_summary = []

                for column in numerical_columns:

                    statistics = column["numerical_statistics"]

                    numerical_summary.append({
                        "Column": column["column_name"],
                        "Minimum": statistics["minimum"],
                        "Maximum": statistics["maximum"],
                        "Mean": float(statistics["mean"]),
                        "Standard Deviation": statistics[
                            "standard_deviation"
                        ]
                    })

                numerical_df = pd.DataFrame(numerical_summary)

                st.dataframe(
                    numerical_df,
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.info(
                    "No numerical columns found in this dataset."
                )

            # CATEGORICAL ANALYSIS

            st.divider()
            st.subheader("Categorical Data Analysis")

            categorical_columns = [
                column
                for column in columns
                if "top_values" in column
            ]

            if categorical_columns:

                for column in categorical_columns:

                    with st.expander(
                        f"{column['column_name']} - Top Values"
                    ):

                        top_values = column["top_values"]

                        if top_values:

                            top_values_df = pd.DataFrame(
                                top_values
                            )

                            st.dataframe(
                                top_values_df,
                                use_container_width=True,
                                hide_index=True
                            )

                            chart_df = top_values_df.set_index(
                                "value"
                            )[["count"]]

                            st.bar_chart(chart_df)

                        else:

                            st.info(
                                "No categorical values available."
                            )

            else:

                st.info(
                    "No categorical columns found in this dataset."
                )

        except Exception as error:

            st.error(
                "Unable to generate dataset analytics."
            )

            print(f"Analytics error: {error}")

    else:

        st.warning(
            "Please upload a dataset to view analytics."
        )
