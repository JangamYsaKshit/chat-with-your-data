
import logging
import re

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.db_connection import engine

from backend.dataset_retrieval import (
    get_dataset_by_id,
    get_dataset_columns
)

from backend.chatbot.sql_validator import validate_sql


logger = logging.getLogger(__name__)

MAX_ROWS = 500
QUERY_TIMEOUT_MS = 10000

TABLE_NAME_PATTERN = re.compile(
    r"^dataset_[0-9a-f]{32}$"
)


def execute_query(validated_query, dataset_id, user_id):
    """
    Execute a validated, read-only dataset query.

    Verifies dataset ownership, retrieves trusted table and
    column metadata, revalidates SQL, and executes the query.
    """

    # 1. Validate input structure.
    if not isinstance(validated_query, dict):
        raise ValueError("Invalid validated query.")

    if validated_query.get("valid") is not True:
        raise ValueError(
            "SQL query has not passed validation."
        )

    sql_query = validated_query.get("sql")

    if not isinstance(sql_query, str) or not sql_query.strip():
        raise ValueError("SQL query cannot be empty.")

    # 2. Validate dataset and user IDs.
    if (
        isinstance(dataset_id, bool)
        or not isinstance(dataset_id, int)
        or dataset_id <= 0
    ):
        raise ValueError(
            "A valid dataset_id is required."
        )

    if (
        isinstance(user_id, bool)
        or not isinstance(user_id, int)
        or user_id <= 0
    ):
        raise ValueError(
            "A valid user_id is required."
        )

    # 3. Retrieve dataset metadata and verify ownership.
    dataset = get_dataset_by_id(
        dataset_id=dataset_id,
        user_id=user_id
    )

    if dataset is None:
        raise ValueError(
            "Dataset not found or you do not have permission "
            "to access it."
        )

    # 4. Retrieve trusted table name from database metadata.
    table_name = dataset.get("table_name")

    if (
        not isinstance(table_name, str)
        or not TABLE_NAME_PATTERN.fullmatch(table_name)
    ):
        raise ValueError(
            "Invalid dataset table name."
        )

    # 5. Verify the supplied table name.
    supplied_table_name = validated_query.get(
        "table_name"
    )

    if supplied_table_name != table_name:
        raise ValueError(
            "The query does not match the selected dataset."
        )

    # 6. Retrieve actual dataset column metadata.
    dataset_columns = get_dataset_columns(
        dataset_id=dataset_id,
        user_id=user_id
    )

    if not isinstance(dataset_columns, list) or not dataset_columns:
        raise ValueError(
            "Dataset column information is unavailable."
        )

    allowed_columns = []

    for column in dataset_columns:

        if not isinstance(column, dict):
            raise ValueError(
                "Invalid dataset column information."
            )

        column_name = column.get("column_name")

        if (
            not isinstance(column_name, str)
            or not column_name.strip()
        ):
            raise ValueError(
                "Invalid dataset column information."
            )

        allowed_columns.append(column_name)

    # 7. Revalidate SQL using trusted table and column metadata.
    verified_query = validate_sql(
        sql_query=sql_query,
        allowed_table=table_name,
        allowed_columns=allowed_columns
    )

    sql_query = verified_query["sql"]

    # 8. Apply MySQL execution-time limit.
    sql_query = re.sub(
        r"^\s*SELECT\b",
        (
            "SELECT "
            f"/*+ MAX_EXECUTION_TIME({QUERY_TIMEOUT_MS}) */"
        ),
        sql_query,
        count=1,
        flags=re.IGNORECASE
    )

    # 9. Execute validated SQL.
    try:

        with engine.connect() as connection:

            result = connection.execute(
                text(sql_query)
            )

            columns = list(result.keys())

            rows = result.fetchmany(
                MAX_ROWS + 1
            )

            truncated = len(rows) > MAX_ROWS

            rows = rows[:MAX_ROWS]

            data = [
                dict(row._mapping)
                for row in rows
            ]

            result.close()

            return {
                "success": True,
                "columns": columns,
                "rows": data,
                "row_count": len(data),
                "truncated": truncated,
                "max_rows": MAX_ROWS,
                "table_name": table_name
            }

    except SQLAlchemyError as error:

        logger.exception(
            "Database query execution failed."
        )

        raise RuntimeError(
            "Database query execution failed. "
            "Please check your question and try again."
        ) from error
