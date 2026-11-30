
import re

from sqlalchemy import text

from backend.db_connection import engine
from backend.dataset_retrieval import get_dataset_by_id


# ==========================================
# 1. Delete a dataset
# ==========================================

def delete_dataset(dataset_id, user_id):

    # Validate dataset ID
    if not isinstance(dataset_id, int) or dataset_id <= 0:
        raise ValueError("A valid dataset_id is required.")

    # Validate user ID
    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("A valid user_id is required.")

    # Verify dataset ownership
    dataset = get_dataset_by_id(
        dataset_id=dataset_id,
        user_id=user_id
    )

    if dataset is None:
        raise ValueError(
            "Dataset not found or you do not have permission to delete it."
        )

    # Get trusted table name from metadata
    table_name = dataset["table_name"]

    # Validate internally generated table name
    if not re.fullmatch(r"dataset_[0-9a-f]{32}", table_name):
        raise ValueError("Invalid dataset table name.")

    # Drop dynamic table and delete metadata
    with engine.begin() as connection:

        # Lock and recheck ownership before deletion
        locked_dataset = connection.execute(
            text("""
                SELECT dataset_id, table_name
                FROM datasets
                WHERE dataset_id = :dataset_id
                AND user_id = :user_id
                FOR UPDATE
            """),
            {
                "dataset_id": dataset_id,
                "user_id": user_id
            }
        ).mappings().first()

        if locked_dataset is None:
            raise ValueError(
                "Dataset not found or you do not have permission to delete it."
            )

        if locked_dataset["table_name"] != table_name:
            raise ValueError("Dataset table information changed. Retry deletion.")

        # Delete the dynamic dataset table
        connection.execute(
            text(f"DROP TABLE IF EXISTS `{table_name}`")
        )

        # Delete dataset metadata
        # dataset_columns and conversations are removed by
        # their ON DELETE CASCADE foreign keys.
        connection.execute(
            text("""
                DELETE FROM datasets
                WHERE dataset_id = :dataset_id
                AND user_id = :user_id
            """),
            {
                "dataset_id": dataset_id,
                "user_id": user_id
            }
        )

    return {
        "dataset_id": dataset_id,
        "dataset_name": dataset["dataset_name"],
        "status": "success",
        "message": "Dataset deleted successfully."
    }
