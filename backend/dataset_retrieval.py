
from sqlalchemy import text

from backend.db_connection import engine


# ==========================================
# 1. Retrieve all datasets for a user
# ==========================================

def get_user_datasets(user_id):

    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("A valid user_id is required.")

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


# ==========================================
# 2. Retrieve one dataset by ID
# ==========================================

def get_dataset_by_id(dataset_id, user_id):

    if not isinstance(dataset_id, int) or dataset_id <= 0:
        raise ValueError("A valid dataset_id is required.")

    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("A valid user_id is required.")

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


# ==========================================
# 3. Retrieve dataset column information
# ==========================================

def get_dataset_columns(dataset_id, user_id):

    if not isinstance(dataset_id, int) or dataset_id <= 0:
        raise ValueError("A valid dataset_id is required.")

    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("A valid user_id is required.")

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
