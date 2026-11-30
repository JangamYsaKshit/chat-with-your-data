
from sqlalchemy import text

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
    if not isinstance(dataset_id, int) or dataset_id <= 0:
        raise ValueError("A valid dataset_id is required.")

    # Validate user ID
    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("A valid user_id is required.")

    # Validate preview limit
    if limit not in ALLOWED_PREVIEW_LIMITS:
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
    if not table_name.startswith("dataset_"):
        raise ValueError("Invalid dataset table name.")

    if not table_name.replace("dataset_", "").isalnum():
        raise ValueError("Invalid dataset table name.")

    # Retrieve dataset rows
    query = text(
        f"SELECT * FROM `{table_name}` LIMIT :row_limit"
    )

    with engine.connect() as connection:

        result = connection.execute(
            query,
            {"row_limit": limit}
        )

        rows = [
            dict(row)
            for row in result.mappings().all()
        ]

    return {
        "dataset_id": dataset["dataset_id"],
        "dataset_name": dataset["dataset_name"],
        "table_name": table_name,
        "columns": list(result.keys()),
        "total_rows_returned": len(rows),
        "preview_limit": limit,
        "data": rows
    }
