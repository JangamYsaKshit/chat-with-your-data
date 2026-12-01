
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.db_connection import engine


# Maximum number of rows returned to the user
MAX_ROWS = 500


def execute_query(validated_query):
    """
    Execute a SQL query that has already passed SQL validation.

    Parameters:
        validated_query (dict): Result returned by validate_sql().

    Returns:
        dict: Query results, column names, row count and truncation status.

    Raises:
        ValueError: If the validated query is invalid.
        RuntimeError: If database execution fails.
    """

    # 1. Validate the input structure
    if not isinstance(validated_query, dict):
        raise ValueError("Invalid validated query.")

    if validated_query.get("valid") is not True:
        raise ValueError("SQL query has not passed validation.")

    sql_query = validated_query.get("sql")
    table_name = validated_query.get("table_name")

    if not isinstance(sql_query, str) or not sql_query.strip():
        raise ValueError("SQL query cannot be empty.")

    if not isinstance(table_name, str) or not table_name.strip():
        raise ValueError("Invalid dataset table name.")

    # 2. Execute the query
    try:
        with engine.connect() as connection:

            result = connection.execute(text(sql_query))

            # 3. Retrieve column names
            columns = list(result.keys())

            # 4. Fetch one extra row to detect truncation
            rows = result.fetchmany(MAX_ROWS + 1)

            truncated = len(rows) > MAX_ROWS

            # 5. Keep only the permitted number of rows
            rows = rows[:MAX_ROWS]

            # 6. Convert database rows into dictionaries
            data = [
                dict(row._mapping)
                for row in rows
            ]

            # 7. Return structured results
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
        # Avoid exposing database credentials or internal details
        raise RuntimeError(
            "Database query execution failed."
        ) from error
