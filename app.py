
import csv
import io
import traceback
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
from backend.chatbot.conversation_manager import (
    get_conversation_history,
    get_user_conversations,
    rename_conversation,
    clear_conversation
)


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

# DEVELOPMENT ONLY:
# Replace this with the authenticated user's ID later.
CURRENT_USER_ID = 1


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


# =========================================================
# 3. CHART GENERATION AND RESULT CACHE
# =========================================================

def create_fallback_visualization(results_df):
    """
    Create a fallback bar chart from query results.

    Uses the first categorical column and first numerical
    column. Returns a Plotly figure or None.
    """

    if results_df is None or results_df.empty:
        return None

    if len(results_df.columns) < 2:
        return None

    try:

        import plotly.express as px

        chart_df = results_df.copy()

        numeric_columns = []
        categorical_columns = []

        for column in chart_df.columns:

            converted = pd.to_numeric(
                chart_df[column],
                errors="coerce"
            )

            non_null_mask = chart_df[column].notna()

            if (
                non_null_mask.any()
                and converted[non_null_mask].notna().all()
            ):
                chart_df[column] = converted
                numeric_columns.append(column)

            else:
                categorical_columns.append(column)

        if not numeric_columns or not categorical_columns:
            return None

        category_column = categorical_columns[0]
        value_column = numeric_columns[0]

        chart_df = chart_df.dropna(
            subset=[
                category_column,
                value_column
            ]
        )

        if chart_df.empty:
            return None

        chart_df[category_column] = (
            chart_df[category_column]
            .astype(str)
            .replace({
                "None": "Uncategorized",
                "nan": "Uncategorized"
            })
        )

        figure = px.bar(
            chart_df,
            x=category_column,
            y=value_column,
            title=f"{value_column} by {category_column}",
            labels={
                category_column: category_column,
                value_column: value_column
            },
            text=value_column
        )

        figure.update_traces(
            texttemplate="%{text:,.2f}",
            textposition="outside"
        )

        figure.update_layout(
            xaxis_title=category_column,
            yaxis_title=value_column,
            xaxis_tickangle=-30,
            uniformtext_minsize=8,
            uniformtext_mode="hide"
        )

        return figure

    except Exception as error:

        print(f"Fallback visualization error: {error}")

        return None


def save_query_results(conversation_id, query_results):
    """
    Save query results in Streamlit session state.

    Results are stored as columns and rows rather than
    storing a Plotly figure. This allows the figure to be
    recreated whenever Streamlit reruns the application.
    """

    if conversation_id is None:
        return

    if not isinstance(query_results, dict):
        return

    columns = query_results.get("columns", [])
    rows = query_results.get("rows", [])

    if not columns:
        return

    if "ai_query_cache" not in st.session_state:
        st.session_state["ai_query_cache"] = {}

    cache_key = (
        CURRENT_USER_ID,
        int(conversation_id)
    )

    st.session_state["ai_query_cache"][cache_key] = {
        "columns": columns,
        "rows": rows
    }


def get_cached_query_results(conversation_id):
    """Retrieve cached query results for a conversation."""

    if conversation_id is None:
        return None

    cache = st.session_state.get(
        "ai_query_cache",
        {}
    )

    cache_key = (
        CURRENT_USER_ID,
        int(conversation_id)
    )

    return cache.get(cache_key)


def display_query_results_and_chart(query_results):
    """
    Display query results and recreate their chart.

    This function is used both immediately after a new
    question and when restoring a conversation.
    """

    if not isinstance(query_results, dict):
        return

    columns = query_results.get("columns", [])
    rows = query_results.get("rows", [])

    if not columns:
        return

    try:

        results_df = pd.DataFrame(
            rows,
            columns=columns
        )

        if results_df.empty:
            return

        st.subheader("Query Results")

        st.dataframe(
            results_df,
            use_container_width=True,
            hide_index=True
        )

        figure = create_fallback_visualization(
            results_df
        )

        if figure is not None:

            st.divider()
            st.subheader("Data Visualization")

            st.caption(
                "Automatically generated from query results."
            )

            st.plotly_chart(
                figure,
                use_container_width=True
            )

    except Exception as error:

        st.error(
            "Unable to display query results or visualization."
        )

        print(f"Query result display error: {error}")


# =========================================================
# 4. SIDEBAR NAVIGATION
# =========================================================

st.sidebar.title("📊 Chat With Your Data")
st.sidebar.caption("AI Data Analyst")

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
# 5. HOME PAGE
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
# 6. UPLOAD DATASET PAGE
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
# 7. MY DATASETS PAGE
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
# 8. AI DATA ANALYST PAGE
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

        st.session_state.pop("ai_conversation_selector", None)
        st.session_state.pop("confirm_conversation_deletion", None)

    if "ai_active_conversation_id" not in st.session_state:
        st.session_state["ai_active_conversation_id"] = None

    if "ai_query_cache" not in st.session_state:
        st.session_state["ai_query_cache"] = {}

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
                "ai_conversation_selector",
                None
            )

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
                key="ai_conversation_selector"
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
                            "ai_conversation_selector",
                            None
                        )

                        st.session_state.pop(
                            "confirm_conversation_deletion",
                            None
                        )

                        # Remove cached results for deleted conversation.
                        cache_key = (
                            CURRENT_USER_ID,
                            int(conversation_id)
                        )

                        st.session_state["ai_query_cache"].pop(
                            cache_key,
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

            for message in conversation_history:

                with st.chat_message(message["role"]):

                    st.markdown(message["content"])

                    generated_sql = message.get("generated_sql")

                    if generated_sql:

                        with st.expander("View generated SQL"):
                            st.code(generated_sql, language="sql")

            # Restore the latest cached query result and chart.
            cached_results = get_cached_query_results(
                conversation_id
            )

            if cached_results is not None:

                display_query_results_and_chart(
                    cached_results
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

                    st.session_state.pop(
                        "ai_conversation_selector",
                        None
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

                # -----------------------------------------
                # DISPLAY GENERATED SQL
                # -----------------------------------------

                generated_sql = response.get("sql")

                if generated_sql:

                    with st.expander("View generated SQL"):
                        st.code(generated_sql, language="sql")

                # -----------------------------------------
                # SAVE AND DISPLAY QUERY RESULTS
                # -----------------------------------------

                query_results = response.get("results")

                active_result_conversation_id = (
                    returned_conversation_id
                    if returned_conversation_id is not None
                    else conversation_id
                )

                if query_results:

                    save_query_results(
                        active_result_conversation_id,
                        query_results
                    )

                    display_query_results_and_chart(
                        query_results
                    )

                # -----------------------------------------
                # ERROR HANDLING
                # -----------------------------------------

                if response.get("success") is False and not answer:

                    st.info(
                        "You can rephrase your question and try again."
                    )

        except Exception as error:

            st.error(
                "AI Data Analyst encountered an error."
            )

            st.exception(error)

            print("AI Data Analyst error:")
            traceback.print_exc()

    st.caption(
        "Conversation messages and generated SQL are saved in MySQL. "
        "Query results and charts are cached for the current session. "
        "They are not yet permanently stored in MySQL."
    )


# =========================================================
# 9. ANALYTICS PAGE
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
