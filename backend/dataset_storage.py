
import logging
import uuid
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.db_connection import engine


logger = logging.getLogger(__name__)


# ==========================================
# 1. Generate a unique SQL table name
# ==========================================

def generate_table_name():
    unique_id = uuid.uuid4().hex
    return f"dataset_{unique_id}"


# ==========================================
# 2. Store DataFrame in MySQL
# ==========================================

def store_dataframe(
    df,
    user_id,
    original_filename,
    file_size_bytes=0
):

    # Validate DataFrame
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    if df.empty:
        raise ValueError("Cannot store an empty dataset.")

    if len(df.columns) == 0:
        raise ValueError("Dataset must contain at least one column.")

    # Validate user ID
    if (
        isinstance(user_id, bool)
        or not isinstance(user_id, int)
        or user_id <= 0
    ):
        raise ValueError("A valid user_id is required.")

    # Validate filename
    if (
        not isinstance(original_filename, str)
        or not original_filename.strip()
    ):
        raise ValueError("A valid original filename is required.")

    filename = Path(original_filename.strip()).name

    if not filename or filename in (".", ".."):
        raise ValueError("A valid original filename is required.")

    dataset_name = Path(filename).stem
    file_type = Path(filename).suffix.lower().lstrip(".")

    if not dataset_name:
        raise ValueError("Could not determine the dataset name.")

    # Validate file size
    if (
        isinstance(file_size_bytes, bool)
        or not isinstance(file_size_bytes, int)
        or file_size_bytes < 0
    ):
        raise ValueError("File size must be a non-negative integer.")

    # Validate column names
    column_names = [str(column) for column in df.columns]

    if any(not name.strip() for name in column_names):
        raise ValueError("Dataset contains blank column names.")

    normalized_names = [
        name.casefold()
        for name in column_names
    ]

    if len(set(normalized_names)) != len(normalized_names):
        raise ValueError("Dataset contains duplicate column names.")

    if any(len(name) > 64 for name in column_names):
        raise ValueError(
            "A column name exceeds MySQL's 64-character limit."
        )

    # Work with string column names
    df = df.copy()
    df.columns = column_names

    # Generate dataset information
    table_name = generate_table_name()

    try:
        # Create physical dataset table
        with engine.begin() as connection:

            df.to_sql(
                name=table_name,
                con=connection,
                if_exists="fail",
                index=False,
                chunksize=1000
            )

            # Insert dataset metadata
            result = connection.execute(
                text("""
                    INSERT INTO datasets (
                        user_id,
                        dataset_name,
                        original_filename,
                        table_name,
                        file_type,
                        total_rows,
                        total_columns,
                        file_size_bytes
                    )
                    VALUES (
                        :user_id,
                        :dataset_name,
                        :original_filename,
                        :table_name,
                        :file_type,
                        :total_rows,
                        :total_columns,
                        :file_size_bytes
                    )
                """),
                {
                    "user_id": user_id,
                    "dataset_name": dataset_name,
                    "original_filename": filename,
                    "table_name": table_name,
                    "file_type": file_type,
                    "total_rows": len(df),
                    "total_columns": len(df.columns),
                    "file_size_bytes": file_size_bytes
                }
            )

            dataset_id = result.lastrowid

            # Prepare column metadata
            column_metadata = []

            for position, column in enumerate(df.columns, start=1):

                column_metadata.append({
                    "dataset_id": dataset_id,
                    "column_name": column,
                    "data_type": str(df[column].dtype),
                    "column_position": position,
                    "missing_values": int(df[column].isna().sum()),
                    "unique_values": int(df[column].nunique())
                })

            # Insert column metadata
            connection.execute(
                text("""
                    INSERT INTO dataset_columns (
                        dataset_id,
                        column_name,
                        data_type,
                        column_position,
                        missing_values,
                        unique_values
                    )
                    VALUES (
                        :dataset_id,
                        :column_name,
                        :data_type,
                        :column_position,
                        :missing_values,
                        :unique_values
                    )
                """),
                column_metadata
            )

        return {
            "dataset_id": dataset_id,
            "table_name": table_name,
            "dataset_name": dataset_name,
            "total_rows": len(df),
            "total_columns": len(df.columns),
            "status": "success"
        }

    except Exception as error:

        logger.exception("Dataset storage failed.")

        # MySQL DDL may implicitly commit table creation.
        # Attempt cleanup even if the operation failed partway through.
        try:
            with engine.begin() as cleanup_connection:
                cleanup_connection.execute(
                    text(f"DROP TABLE IF EXISTS `{table_name}`")
                )

        except SQLAlchemyError:
            logger.exception(
                "Could not clean up the generated dataset table: %s",
                table_name
            )

        if isinstance(error, (ValueError, TypeError)):
            raise

        if isinstance(error, SQLAlchemyError):
            raise RuntimeError(
                "Could not store the dataset in the database. "
                "Please try again."
            ) from error

        raise
