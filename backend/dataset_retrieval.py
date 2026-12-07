
import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.db_connection import engine


logger = logging.getLogger(__name__)


# ==========================================
# 1. Validate IDs
# ==========================================

def _validate_id(value, field_name):

    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value <= 0
    ):
        raise ValueError(f"A valid {field_name} is required.")


# ==========================================
# 2. Retrieve all datasets for a user
# ==========================================

def get_user_datasets(user_id):

    _validate_id(user_id, "user_id")

    query = text("""
        SELECT
            dataset_id,
            dataset_name,
            original_filename,
            table_name,
            file_type,
            total_rows,
            total_columns,
            file_size_bytes,
            created_at
        FROM datasets
        WHERE user_id = :user_id
        ORDER BY created_at DESC
    """)

    try:
        with engine.connect() as connection:

            result = connection.execute(
                query,
                {"user_id": user_id}
            )

            datasets = [
                dict(row)
                for row in result.mappings().all()
            ]

        return datasets

    except SQLAlchemyError as error:
        logger.exception("Retrieving user datasets failed.")
        raise RuntimeError(
            "Could not retrieve your datasets. Please try again."
        ) from error


# ==========================================
# 3. Retrieve one dataset by ID
# ==========================================

def get_dataset_by_id(dataset_id, user_id):

    _validate_id(dataset_id, "dataset_id")
    _validate_id(user_id, "user_id")

    query = text("""
        SELECT
            dataset_id,
            user_id,
            dataset_name,
            original_filename,
            table_name,
            file_type,
            total_rows,
            total_columns,
            file_size_bytes,
            created_at
        FROM datasets
        WHERE dataset_id = :dataset_id
          AND user_id = :user_id
    """)

    try:
        with engine.connect() as connection:

            result = connection.execute(
                query,
                {
                    "dataset_id": dataset_id,
                    "user_id": user_id
                }
            )

            dataset = result.mappings().first()

        if dataset is None:
            return None

        return dict(dataset)

    except SQLAlchemyError as error:
        logger.exception("Retrieving dataset by ID failed.")
        raise RuntimeError(
            "Could not retrieve the dataset. Please try again."
        ) from error


# ==========================================
# 4. Retrieve dataset column information
# ==========================================

def get_dataset_columns(dataset_id, user_id):

    _validate_id(dataset_id, "dataset_id")
    _validate_id(user_id, "user_id")

    query = text("""
        SELECT
            dc.column_id,
            dc.dataset_id,
            dc.column_name,
            dc.data_type,
            dc.column_position,
            dc.missing_values,
            dc.unique_values
        FROM dataset_columns AS dc
        INNER JOIN datasets AS d
            ON dc.dataset_id = d.dataset_id
        WHERE dc.dataset_id = :dataset_id
          AND d.user_id = :user_id
        ORDER BY dc.column_position ASC
    """)

    try:
        with engine.connect() as connection:

            result = connection.execute(
                query,
                {
                    "dataset_id": dataset_id,
                    "user_id": user_id
                }
            )

            columns = [
                dict(row)
                for row in result.mappings().all()
            ]

        return columns

    except SQLAlchemyError as error:
        logger.exception("Retrieving dataset columns failed.")
        raise RuntimeError(
            "Could not retrieve dataset column information. "
            "Please try again."
        ) from error
