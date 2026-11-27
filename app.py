
import streamlit as st
import pandas as pd

# ==========================================
# 1. PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Chat With Your Data",
    page_icon="📊",
    layout="wide"
)

# ==========================================
# 2. APPLICATION SETTINGS
# ==========================================

MAX_FILE_SIZE_MB = 25
MAX_ROWS = 100_000

# ==========================================
# 3. SIDEBAR NAVIGATION
# ==========================================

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


# ==========================================
# 4. HOME PAGE
# ==========================================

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
    st.info("Your uploaded datasets will appear here after processing.")


# ==========================================
# 5. UPLOAD DATASET PAGE
# ==========================================

elif page == "Upload Dataset":

    st.title("Upload Dataset")

    st.write(
        "Upload a CSV or Excel file to start exploring your data."
    )

    st.caption(
        f"Supported formats: CSV, XLSX | "
        f"Maximum file size: {MAX_FILE_SIZE_MB} MB | "
        f"Maximum rows: {MAX_ROWS:,}"
    )

    # --------------------------------------
    # FILE UPLOADER
    # --------------------------------------

    uploaded_file = st.file_uploader(
        "Choose your dataset",
        type=["csv", "xlsx"],
        accept_multiple_files=False,
        key="dataset_uploader"
    )

    if uploaded_file is not None:

        try:

            # ----------------------------------
            # FILE SIZE VALIDATION
            # ----------------------------------

            file_size_mb = uploaded_file.size / (1024 * 1024)

            if file_size_mb > MAX_FILE_SIZE_MB:

                st.error(
                    f"File is too large! Maximum allowed size "
                    f"is {MAX_FILE_SIZE_MB} MB."
                )

                st.stop()

            # ----------------------------------
            # READ DATASET
            # ----------------------------------

            file_name = uploaded_file.name

            if file_name.lower().endswith(".csv"):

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

            elif file_name.lower().endswith(".xlsx"):

                df = pd.read_excel(
                    uploaded_file,
                    engine="openpyxl"
                )

            else:

                st.error("Unsupported file format.")
                st.stop()

            # ----------------------------------
            # BASIC DATASET VALIDATION
            # ----------------------------------

            if df.empty:

                st.error("The uploaded dataset is empty.")
                st.stop()

            if len(df.columns) == 0:

                st.error("The dataset does not contain any columns.")
                st.stop()

            if len(df) > MAX_ROWS:

                st.error(
                    f"Dataset contains {len(df):,} rows. "
                    f"Maximum allowed is {MAX_ROWS:,} rows."
                )

                st.stop()

            # ----------------------------------
            # STORE DATASET IN SESSION STATE
            # ----------------------------------

            st.session_state["dataset_df"] = df
            st.session_state["dataset_name"] = file_name

            # ----------------------------------
            # SUCCESS MESSAGE
            # ----------------------------------

            st.success(
                f"Dataset '{file_name}' uploaded and processed successfully!"
            )

            st.divider()

            # ----------------------------------
            # DATASET OVERVIEW
            # ----------------------------------

            st.subheader("📊 Dataset Overview")

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric("Total Rows", f"{df.shape[0]:,}")

            with col2:
                st.metric("Total Columns", f"{df.shape[1]:,}")

            with col3:
                st.metric("File Size", f"{file_size_mb:.2f} MB")

            with col4:
                st.metric(
                    "Duplicate Rows",
                    f"{df.duplicated().sum():,}"
                )

            st.divider()

            # ----------------------------------
            # DATASET PREVIEW
            # ----------------------------------

            st.subheader("👀 Dataset Preview")

            preview_rows = st.slider(
                "Number of rows to display",
                min_value=5,
                max_value=min(50, len(df)),
                value=min(10, len(df))
            )

            st.dataframe(
                df.head(preview_rows),
                use_container_width=True
            )

            st.divider()

            # ----------------------------------
            # COLUMN INFORMATION
            # ----------------------------------

            st.subheader("📋 Column Information")

            column_info = pd.DataFrame({
                "Column Name": df.columns.astype(str),
                "Data Type": df.dtypes.astype(str).values,
                "Non-Null Values": df.notna().sum().values,
                "Missing Values": df.isna().sum().values,
                "Unique Values": df.nunique().values
            })

            st.dataframe(
                column_info,
                use_container_width=True,
                hide_index=True
            )

            st.divider()

            # ----------------------------------
            # DATA QUALITY ANALYSIS
            # ----------------------------------

            st.subheader("🔍 Data Quality Analysis")

            total_missing = int(df.isna().sum().sum())

            duplicate_rows = int(df.duplicated().sum())

            empty_columns = int(
                df.isna().all().sum()
            )

            quality_col1, quality_col2, quality_col3 = st.columns(3)

            with quality_col1:
                st.metric(
                    "Missing Values",
                    f"{total_missing:,}"
                )

            with quality_col2:
                st.metric(
                    "Duplicate Rows",
                    f"{duplicate_rows:,}"
                )

            with quality_col3:
                st.metric(
                    "Empty Columns",
                    f"{empty_columns:,}"
                )

            # Missing value details

            missing_info = df.isna().sum()

            missing_info = missing_info[
                missing_info > 0
            ]

            if not missing_info.empty:

                st.write("**Missing Values by Column**")

                missing_df = pd.DataFrame({
                    "Column Name": missing_info.index.astype(str),
                    "Missing Values": missing_info.values
                })

                st.dataframe(
                    missing_df,
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.success("No missing values found!")

            # Empty column details

            empty_column_names = df.columns[
                df.isna().all()
            ].astype(str).tolist()

            if empty_column_names:

                st.warning(
                    f"Completely empty columns: "
                    f"{', '.join(empty_column_names)}"
                )

            st.divider()

            # ----------------------------------
            # DATASET COMPLETION STATUS
            # ----------------------------------

            st.subheader("✅ Dataset Processing Complete")

            st.write(
                "Your dataset has been successfully read, "
                "validated and analysed."
            )

            st.info(
                "Database storage and AI-powered analysis "
                "will be implemented in later development phases."
            )

        except Exception as error:

            st.error(
                f"Unable to process the uploaded file: {error}"
            )


# ==========================================
# 6. MY DATASETS PAGE
# ==========================================

elif page == "My Datasets":

    st.title("My Datasets")

    if "dataset_df" in st.session_state:

        st.success("You have a dataset loaded in this session.")

        st.write(
            f"**Dataset Name:** "
            f"{st.session_state['dataset_name']}"
        )

        st.write(
            f"**Rows:** "
            f"{len(st.session_state['dataset_df']):,}"
        )

        st.write(
            f"**Columns:** "
            f"{len(st.session_state['dataset_df'].columns):,}"
        )

        st.dataframe(
            st.session_state["dataset_df"].head(10),
            use_container_width=True
        )

    else:

        st.info("You haven't uploaded any datasets yet.")


# ==========================================
# 7. AI DATA ANALYST PAGE
# ==========================================

elif page == "AI Data Analyst":

    st.title("AI Data Analyst")

    st.write(
        "Ask questions about your datasets "
        "and receive analytical insights."
    )

    if "dataset_df" not in st.session_state:

        st.warning("Please upload a dataset first.")

    else:

        st.success(
            f"Selected Dataset: {st.session_state['dataset_name']}"
        )

    st.info(
        "Natural-language question answering and "
        "AI integration will be implemented later."
    )

    question = st.chat_input(
        "Ask something about your data..."
    )

    if question:

        st.write("Your question:", question)

        st.info(
            "AI response functionality will be implemented later."
        )


# ==========================================
# 8. ANALYTICS PAGE
# ==========================================

elif page == "Analytics":

    st.title("Analytics Dashboard")

    st.info(
        "Your charts, visualizations and analytical "
        "summaries will be implemented in a later phase."
    )
