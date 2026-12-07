
import logging
import re

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.db_connection import engine


logger = logging.getLogger(__name__)


# ==========================================
# 1. Delete a dataset
# ==========================================

def delete_dataset(dataset_id, user_id):

    # Validate dataset ID
    if (
        isinstance(dataset_id, bool)
        or not isinstance(dataset_id, int)
        or dataset_id <= 0
    ):
        raise ValueError("A valid dataset_id is required.")

    # Validate user ID
    if (
        isinstance(user_id, bool)
        or not isinstance(user_id, int)
        or user_id <= 0
    ):
        raise ValueError("A valid user_id is required.")

    # Verify ownership and delete metadata
    try:
        with engine.begin() as connection:

            dataset = connection.execute(
                text("""
                    SELECT dataset_id, dataset_name, table_name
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

            if dataset is None:
                raise ValueError(
                    "Dataset not found or you do not have permission "
                    "to delete it."
                )

            # Get trusted table name from database metadata
            table_name = dataset["table_name"]
            dataset_name = dataset["dataset_name"]

            # Validate internally generated table name
            if (
                not isinstance(table_name, str)
                or not re.fullmatch(r"dataset_[0-9a-f]{32}", table_name)
            ):
                raise ValueError("Invalid dataset table name.")

            # Delete dataset metadata
            # Related records must have ON DELETE CASCADE
            # foreign keys configured in the database.
            result = connection.execute(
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

            if result.rowcount != 1:
                raise RuntimeError(
                    "Dataset metadata could not be deleted."
                )

    except ValueError:
        raise

    except SQLAlchemyError as error:
        logger.exception("Dataset metadata deletion failed.")
        raise RuntimeError(
            "Could not delete dataset metadata. Please try again."
        ) from error

    # Drop physical table separately.
    # MySQL DDL causes an implicit commit, so this operation
    # cannot be rolled back with the metadata transaction.
    try:
        with engine.begin() as connection:
            connection.execute(
                text(f"DROP TABLE IF EXISTS `{table_name}`")
            )

    except SQLAlchemyError as error:
        logger.exception(
            "Dataset metadata was deleted, but physical table cleanup failed."
        )
        raise RuntimeError(
            "Dataset metadata was deleted, but its physical SQL table "
            "could not be removed. Administrator cleanup is required."
        ) from error

    return {
        "dataset_id": dataset_id,
        "dataset_name": dataset_name,
        "status": "success",
        "message": "Dataset deleted successfully."
    }
