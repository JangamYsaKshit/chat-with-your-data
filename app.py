
import csv
import io
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st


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
# 2. SESSION STATE
# =========================================================

if "dataset_df" not in st.session_state:
    st.session_state["dataset_df"] = None

if "dataset_name" not in st.session_state:
    st.session_state["dataset_name"] = None


# =========================================================
# 3. HELPER FUNCTIONS
# =========================================================

def get_csv_headers(uploaded_file):
    """
    Read the original CSV headers before Pandas processes them.
    This helps detect duplicate column names.
    """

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
    """
    Read the original Excel headers before Pandas processes them.
    """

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
    """
    Validate missing and duplicate column names.
    """

    if headers is None or len(headers) == 0:
        raise ValueError(
            "The dataset does not contain column names."
        )

    # Check for blank or missing column names
    for header in headers:

        if header is None or str(header).strip() == "":
            raise ValueError(
                "The dataset contains missing or blank column names. "
                "Please provide a name for every column."
            )

    # Check for duplicate column names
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
    """
    Read CSV or Excel files after checking their original headers.
    """

    uploaded_file.seek(0)

    if file_extension == ".csv":

        # Read original headers before Pandas changes them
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

        # Read original Excel headers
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

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "Uploaded Datasets",
            1 if st.session_state["dataset_df"] is not None else 0
        )

    with col2:
        if st.session_state["dataset_df"] is not None:
            st.metric(
                "Total Rows",
                f"{len(st.session_state['dataset_df']):,}"
            )
        else:
            st.metric("Total Rows", 0)

    with col3:
        if st.session_state["dataset_df"] is not None:
            st.metric(
                "Total Columns",
                len(st.session_state["dataset_df"].columns)
            )
        else:
            st.metric("Total Columns", 0)

    st.divider()

    st.subheader("Getting Started")

    st.write("1. Upload a CSV or Excel dataset.")

    st.write("2. Preview and validate your dataset.")

    st.write("3. Explore your data.")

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

        st.write(f"**File size:** {file_size_mb:.2f} MB")

        try:

            # ---------------------------------------------
            # FILE SIZE VALIDATION
            # ---------------------------------------------

            if file_size_mb > MAX_FILE_SIZE_MB:

                raise ValueError(
                    f"File size exceeds the maximum limit "
                    f"of {MAX_FILE_SIZE_MB} MB."
                )

            # ---------------------------------------------
            # FILE FORMAT VALIDATION
            # ---------------------------------------------

            if file_extension not in SUPPORTED_EXTENSIONS:

                raise ValueError(
                    "Unsupported file format. "
                    "Please upload a CSV or XLSX file."
                )

            # ---------------------------------------------
            # LOAD DATASET
            # ---------------------------------------------

            df = load_dataset(
                uploaded_file,
                file_extension
            )

            # ---------------------------------------------
            # DATASET VALIDATION
            # ---------------------------------------------

            validate_dataset(df)

            # ---------------------------------------------
            # SAVE DATASET IN SESSION
            # ---------------------------------------------

            st.session_state["dataset_df"] = df

            st.session_state["dataset_name"] = file_name

            st.success("Dataset uploaded successfully!")

            st.divider()

            # ---------------------------------------------
            # DATASET SUMMARY
            # ---------------------------------------------

            st.subheader("Dataset Overview")

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric(
                    "Total Rows",
                    f"{len(df):,}"
                )

            with col2:
                st.metric(
                    "Total Columns",
                    len(df.columns)
                )

            with col3:
                st.metric(
                    "File Size",
                    f"{file_size_mb:.2f} MB"
                )

            with col4:
                st.metric(
                    "Duplicate Rows",
                    int(df.duplicated().sum())
                )

            # ---------------------------------------------
            # DATASET PREVIEW
            # ---------------------------------------------

            st.divider()

            st.subheader("Dataset Preview")

            preview_rows = st.slider(
                "Select number of rows to preview",
                min_value=1,
                max_value=min(50, len(df)),
                value=min(10, len(df)
                )
            )

            st.dataframe(
                df.head(preview_rows),
                use_container_width=True
            )

            # ---------------------------------------------
            # COLUMN INFORMATION
            # ---------------------------------------------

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

            # ---------------------------------------------
            # DATA QUALITY ANALYSIS
            # ---------------------------------------------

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
                st.metric(
                    "Missing Values",
                    total_missing
                )

            with col2:
                st.metric(
                    "Duplicate Rows",
                    duplicate_rows
                )

            with col3:
                st.metric(
                    "Empty Columns",
                    len(empty_columns)
                )

            if total_missing > 0:

                st.warning(
                    "Missing values were detected in your dataset."
                )

                missing_info = df.isna().sum()

                missing_info = missing_info[
                    missing_info > 0
                ]

                st.write("Missing values by column:")

                st.dataframe(
                    missing_info.rename(
                        "Missing Values"
                    ),
                    use_container_width=True
                )

            else:

                st.success(
                    "No missing values detected."
                )

            if duplicate_rows > 0:

                st.warning(
                    f"{duplicate_rows} duplicate rows detected."
                )

            else:

                st.success(
                    "No duplicate rows detected."
                )

            if empty_columns:

                st.warning(
                    "Completely empty columns: "
                    + ", ".join(empty_columns)
                )

            st.divider()

            st.success(
                "Dataset validation and profiling completed."
            )

        # ---------------------------------------------
        # ERROR HANDLING
        # ---------------------------------------------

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

        except Exception:

            st.error(
                "Unable to process this file. "
                "Please check that it is a valid CSV or Excel file."
            )


# =========================================================
# 7. MY DATASETS PAGE
# =========================================================

elif page == "My Datasets":

    st.title("🗂️ My Datasets")

    df = st.session_state["dataset_df"]

    if df is not None:

        st.success("You have an uploaded dataset.")

        st.write(
            f"**Dataset Name:** {st.session_state['dataset_name']}"
        )

        st.write(
            f"**Rows:** {len(df):,}"
        )

        st.write(
            f"**Columns:** {len(df.columns)}"
        )

        st.subheader("Dataset Preview")

        st.dataframe(
            df.head(10),
            use_container_width=True
        )

        if st.button("Remove Dataset"):

            st.session_state["dataset_df"] = None

            st.session_state["dataset_name"] = None

            st.success("Dataset removed from the current session.")

            st.rerun()

    else:

        st.info(
            "No dataset uploaded yet. "
            "Go to Upload Dataset to upload your first dataset."
        )


# =========================================================
# 8. AI DATA ANALYST PAGE
# =========================================================

elif page == "AI Data Analyst":

    st.title("🤖 AI Data Analyst")

    df = st.session_state["dataset_df"]

    if df is not None:

        st.success(
            f"Connected dataset: {st.session_state['dataset_name']}"
        )

        st.write(
            "The AI chatbot functionality will be implemented "
            "in a later development phase."
        )

        user_question = st.chat_input(
            "Ask a question about your dataset..."
        )

        if user_question:

            st.chat_message("user").write(user_question)

            st.chat_message("assistant").write(
                "AI analysis is not connected yet. "
                "We will implement this feature in the chatbot phase."
            )

    else:

        st.warning(
            "Please upload a dataset before using the AI Data Analyst."
        )


# =========================================================
# 9. ANALYTICS PAGE
# =========================================================

elif page == "Analytics":

    st.title("📈 Analytics")

    df = st.session_state["dataset_df"]

    if df is not None:

        st.subheader("Numerical Data Summary")

        numerical_df = df.select_dtypes(
            include="number"
        )

        if not numerical_df.empty:

            st.dataframe(
                numerical_df.describe(),
                use_container_width=True
            )

        else:

            st.info(
                "No numerical columns found in this dataset."
            )

    else:

        st.warning(
            "Please upload a dataset to view analytics."
        )
