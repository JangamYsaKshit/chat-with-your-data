
from datetime import date, datetime
from decimal import Decimal
import math


# ============================================================
# CONFIGURATION
# ============================================================

MAX_AI_RESULT_ROWS = 100


# ============================================================
# 1. VALUE CONVERSION
# ============================================================

def convert_value(value):
    """
    Convert database values into JSON-friendly Python values.

    Handles:
        Decimal
        Date
        Datetime
        NaN
        Infinity
        None

    Non-finite numeric values are converted to None.
    """

    # Handle Decimal values.
    if isinstance(value, Decimal):

        if not value.is_finite():
            return None

        converted_value = float(value)

        # Avoid returning infinity after float conversion
        # of an extremely large but finite Decimal.
        if not math.isfinite(converted_value):
            return str(value)

        return converted_value

    # Handle datetime before date.
    if isinstance(value, datetime):
        return value.isoformat()

    if isinstance(value, date):
        return value.isoformat()

    # Handle floating-point NaN and infinity.
    if isinstance(value, float) and not math.isfinite(value):
        return None

    return value


# ============================================================
# 2. QUERY RESULT VALIDATION
# ============================================================

def _validate_query_result(query_result):
    """
    Validate the structure of the database query result.
    """

    if not isinstance(query_result, dict):
        raise ValueError("Query result must be a dictionary.")

    if query_result.get("success") is not True:
        raise ValueError("Query execution was not successful.")

    columns = query_result.get("columns")
    rows = query_result.get("rows")

    if not isinstance(columns, list):
        raise ValueError("Invalid column information.")

    if not isinstance(rows, list):
        raise ValueError("Invalid row information.")

    # Validate and normalize column names.
    formatted_columns = []

    for column in columns:

        if column is None:
            raise ValueError("Column names cannot be empty.")

        column_name = str(column)

        if not column_name.strip():
            raise ValueError("Column names cannot be empty.")

        formatted_columns.append(column_name)

    # Detect duplicate column names.
    if len(formatted_columns) != len(set(formatted_columns)):
        raise ValueError("Duplicate column names are not allowed.")

    # Validate row structures.
    expected_columns = set(formatted_columns)

    for row in rows:

        if not isinstance(row, dict):
            raise ValueError("Each row must be a dictionary.")

        actual_columns = set(row.keys())

        missing_columns = expected_columns - actual_columns
        unexpected_columns = actual_columns - expected_columns

        if missing_columns:
            raise ValueError(
                "Row contains missing columns: "
                f"{sorted(missing_columns, key=str)}"
            )

        if unexpected_columns:
            raise ValueError(
                "Row contains unexpected columns: "
                f"{sorted(unexpected_columns, key=str)}"
            )

    # Validate optional truncation metadata.
    truncated = query_result.get("truncated", False)

    if not isinstance(truncated, bool):
        raise ValueError("Truncated metadata must be a boolean.")

    # Validate optional maximum row metadata.
    max_rows = query_result.get("max_rows")

    if max_rows is not None:

        if (
            not isinstance(max_rows, int)
            or isinstance(max_rows, bool)
            or max_rows <= 0
        ):
            raise ValueError("Maximum row count must be a positive integer.")

    # Validate optional table name.
    table_name = query_result.get("table_name")

    if table_name is not None:

        if not isinstance(table_name, str) or not table_name.strip():
            raise ValueError("Invalid table name.")

    return formatted_columns, rows, truncated, max_rows, table_name


# ============================================================
# 3. FORMAT QUERY RESULTS
# ============================================================

def format_query_results(query_result):
    """
    Format SQL query results into a structured dictionary.

    Parameters:
        query_result (dict): Output from query_executor.py.

    Returns:
        dict: Formatted query results.
    """

    # 1. Validate input and metadata.
    (
        formatted_columns,
        rows,
        truncated,
        max_rows,
        table_name
    ) = _validate_query_result(query_result)

    # 2. Convert row values.
    formatted_rows = []

    for row in rows:

        formatted_row = {}

        for column in formatted_columns:

            value = row[column]

            formatted_row[column] = convert_value(value)

        formatted_rows.append(formatted_row)

    # 3. Calculate actual row count.
    row_count = len(formatted_rows)

    # 4. Return structured output.
    return {
        "success": True,
        "columns": formatted_columns,
        "rows": formatted_rows,
        "row_count": row_count,
        "truncated": truncated,
        "max_rows": max_rows,
        "table_name": table_name
    }


# ============================================================
# 4. VALIDATE FORMATTED RESULTS
# ============================================================

def _validate_formatted_result(formatted_result):
    """
    Validate the structure of already formatted query results.
    """

    if not isinstance(formatted_result, dict):
        raise ValueError("Formatted result must be a dictionary.")

    if formatted_result.get("success") is not True:
        raise ValueError("Invalid formatted result.")

    required_fields = [
        "columns",
        "rows",
        "row_count"
    ]

    for field in required_fields:

        if field not in formatted_result:
            raise ValueError(
                f"Formatted result is missing required field: {field}"
            )

    columns = formatted_result["columns"]
    rows = formatted_result["rows"]
    row_count = formatted_result["row_count"]

    if not isinstance(columns, list):
        raise ValueError("Invalid formatted column information.")

    if not isinstance(rows, list):
        raise ValueError("Invalid formatted row information.")

    if (
        not isinstance(row_count, int)
        or isinstance(row_count, bool)
        or row_count < 0
    ):
        raise ValueError("Invalid row count.")

    if row_count != len(rows):
        raise ValueError(
            "Row count does not match the actual number of rows."
        )

    # Validate column names.
    for column in columns:

        if not isinstance(column, str) or not column.strip():
            raise ValueError("Invalid formatted column name.")

    if len(columns) != len(set(columns)):
        raise ValueError("Duplicate formatted column names.")

    expected_columns = set(columns)

    # Validate each formatted row.
    for row in rows:

        if not isinstance(row, dict):
            raise ValueError("Each formatted row must be a dictionary.")

        actual_columns = set(row.keys())

        if actual_columns != expected_columns:
            raise ValueError(
                "Formatted row columns do not match the column definition."
            )

    # Validate optional truncation metadata.
    truncated = formatted_result.get("truncated", False)

    if not isinstance(truncated, bool):
        raise ValueError("Truncated metadata must be a boolean.")

    return columns, rows, row_count, truncated


# ============================================================
# 5. CONVERT VALUES INTO READABLE TEXT
# ============================================================

def _format_ai_value(value):
    """
    Convert an individual value into readable AI-friendly text.
    """

    if value is None:
        return "NULL"

    if isinstance(value, bool):
        return str(value)

    return str(value)


# ============================================================
# 6. FORMAT RESULTS FOR AI
# ============================================================

def format_results_for_ai(formatted_result):
    """
    Convert formatted SQL results into readable text for the AI.

    Limits the number of rows included in the AI prompt while
    preserving the complete formatted result for the application.
    """

    # 1. Validate formatted results.
    (
        columns,
        rows,
        row_count,
        truncated
    ) = _validate_formatted_result(formatted_result)

    # 2. Handle empty results.
    if row_count == 0:
        return (
            "The query executed successfully "
            "but returned no records."
        )

    # 3. Limit the number of rows sent to the AI.
    displayed_rows = rows[:MAX_AI_RESULT_ROWS]

    output = []

    output.append(
        f"Columns: {', '.join(columns)}"
    )

    output.append(
        f"Number of returned records: {row_count}"
    )

    output.append("Query Results:")

    # 4. Format individual rows.
    for index, row in enumerate(displayed_rows, start=1):

        row_information = ", ".join(
            f"{column}: {_format_ai_value(row[column])}"
            for column in columns
        )

        output.append(
            f"Record {index}: {row_information}"
        )

    # 5. Mention AI output row limitation.
    if len(rows) > MAX_AI_RESULT_ROWS:

        output.append(
            f"Note: Only the first {MAX_AI_RESULT_ROWS} records "
            "are included in this AI explanation input."
        )

    # 6. Mention SQL query truncation.
    if truncated:

        output.append(
            "Note: Results were limited because "
            "the maximum row limit was reached."
        )

    return "\n".join(output)
