
import logging
import re

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.db_connection import engine
from backend.dataset_retrieval import get_dataset_by_id
from backend.chatbot.sql_validator import validate_sql


logger = logging.getLogger(__name__)

MAX_ROWS = 500
QUERY_TIMEOUT_MS = 10000


def execute_query(validated_query, dataset_id, user_id):
    """
    Execute a validated, read-only dataset query.

    Verifies dataset ownership before execution and retrieves
    the trusted table name directly from database metadata.
    """

    # 1. Validate input structure.
    if not isinstance(validated_query, dict):
        raise ValueError("Invalid validated query.")

    if validated_query.get("valid") is not True:
        raise ValueError("SQL query has not passed validation.")

    sql_query = validated_query.get("sql")

    if not isinstance(sql_query, str) or not sql_query.strip():
        raise ValueError("SQL query cannot be empty.")

    # 2. Validate dataset and user IDs.
    if isinstance(dataset_id, bool) or not isinstance(dataset_id, int) or dataset_id <= 0:
        raise ValueError("A valid dataset_id is required.")

    if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("A valid user_id is required.")

    # 3. Retrieve dataset metadata and verify ownership.
    dataset = get_dataset_by_id(
        dataset_id=dataset_id,
        user_id=user_id
    )

    if dataset is None:
        raise ValueError(
            "Dataset not found or you do not have permission to access it."
        )

    # 4. Retrieve trusted table name from database metadata.
    table_name = dataset["table_name"]

    if not isinstance(table_name, str):
        raise ValueError("Invalid dataset table name.")

    if not re.fullmatch(r"dataset_[0-9a-f]{32}", table_name):
        raise ValueError("Invalid dataset table name.")

    # 5. Ensure the supplied table name matches the database metadata.
    supplied_table_name = validated_query.get("table_name")

    if supplied_table_name != table_name:
        raise ValueError(
            "The query does not match the selected dataset."
        )

    # 6. Revalidate SQL using the trusted table name.
    verified_query = validate_sql(
        sql_query,
        table_name
    )

    sql_query = verified_query["sql"]

    # 7. Apply MySQL execution-time limit.
    sql_query = re.sub(
        r"^\s*SELECT\b",
        f"SELECT /*+ MAX_EXECUTION_TIME({QUERY_TIMEOUT_MS}) */",
        sql_query,
        count=1,
        flags=re.IGNORECASE
    )

    # 8. Execute the validated query.
    try:
        with engine.connect() as connection:

            result = connection.execute(text(sql_query))

            columns = list(result.keys())

            rows = result.fetchmany(MAX_ROWS + 1)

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
        logger.exception("Database query execution failed.")

        raise RuntimeError(
            "Database query execution failed. "
            "Please check your question and try again."
        ) from error
