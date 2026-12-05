
import logging
import re

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.db_connection import engine
from backend.chatbot.sql_validator import validate_sql


logger = logging.getLogger(__name__)

MAX_ROWS = 500
QUERY_TIMEOUT_MS = 10000


def execute_query(validated_query):
    """
    Execute a validated, read-only dataset query.

    Returns a structured result containing rows, columns,
    row count and truncation status.
    """

    if not isinstance(validated_query, dict):
        raise ValueError("Invalid validated query.")

    if validated_query.get("valid") is not True:
        raise ValueError("SQL query has not passed validation.")

    sql_query = validated_query.get("sql")
    table_name = validated_query.get("table_name")

    if not isinstance(sql_query, str) or not sql_query.strip():
        raise ValueError("SQL query cannot be empty.")

    if not isinstance(table_name, str):
        raise ValueError("Invalid dataset table name.")

    # Revalidate instead of trusting the supplied dictionary.
    verified_query = validate_sql(
        sql_query,
        table_name
    )

    sql_query = verified_query["sql"]

    # MySQL optimizer hint for SELECT execution time.
    sql_query = re.sub(
        r"^\s*SELECT\b",
        f"SELECT /*+ MAX_EXECUTION_TIME({QUERY_TIMEOUT_MS}) */",
        sql_query,
        count=1,
        flags=re.IGNORECASE
    )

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
