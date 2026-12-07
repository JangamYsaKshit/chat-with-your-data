
import re

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.db_connection import engine
from backend.dataset_retrieval import get_dataset_by_id


# ==========================================
# 1. Preview allowed row limits
# ==========================================

ALLOWED_PREVIEW_LIMITS = [10, 25, 50, 100]


# ==========================================
# 2. Preview dataset rows
# ==========================================

def preview_dataset(dataset_id, user_id, limit=10):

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

    # Validate preview limit
    if (
        isinstance(limit, bool)
        or not isinstance(limit, int)
        or limit not in ALLOWED_PREVIEW_LIMITS
    ):
        raise ValueError(
            f"Preview limit must be one of {ALLOWED_PREVIEW_LIMITS}."
        )

    # Verify dataset ownership
    dataset = get_dataset_by_id(
        dataset_id=dataset_id,
        user_id=user_id
    )

    if dataset is None:
        raise ValueError(
            "Dataset not found or you do not have permission to access it."
        )

    # Get trusted table name from database metadata
    table_name = dataset["table_name"]

    # Validate internally generated table name
    if (
        not isinstance(table_name, str)
        or not re.fullmatch(r"dataset_[0-9a-f]{32}", table_name)
    ):
        raise ValueError("Invalid dataset table name.")

    # Retrieve dataset rows
    query = text(
        f"SELECT * FROM `{table_name}` LIMIT :row_limit"
    )

    try:
        with engine.connect() as connection:

            result = connection.execute(
                query,
                {"row_limit": limit}
            )

            # Capture column names before fetching rows
            columns = list(result.keys())

            rows = [
                dict(row)
                for row in result.mappings().all()
            ]

    except SQLAlchemyError as error:
        raise RuntimeError(
            "Could not retrieve dataset preview. Please try again."
        ) from error

    return {
        "dataset_id": dataset["dataset_id"],
        "dataset_name": dataset["dataset_name"],
        "table_name": table_name,
        "columns": columns,
        "total_rows_returned": len(rows),
        "preview_limit": limit,
        "data": rows
    }
