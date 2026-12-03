
from datetime import date, datetime
from decimal import Decimal
import math


def convert_value(value):
    """
    Convert database values into JSON-friendly Python values.

    Handles:
        Decimal
        Date
        Datetime
        NaN and Infinity
    """

    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, float) and not math.isfinite(value):
        return None

    return value


def format_query_results(query_result):
    """
    Format SQL query results into a structured dictionary.

    Parameters:
        query_result (dict): Output from query_executor.py.

    Returns:
        dict: Formatted query results.
    """

    # 1. Validate input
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

    # 2. Format column names
    formatted_columns = [
        str(column)
        for column in columns
    ]

    # 3. Format row values
    formatted_rows = []

    for row in rows:

        if not isinstance(row, dict):
            raise ValueError("Each row must be a dictionary.")

        formatted_row = {}

        for column in formatted_columns:

            value = row.get(column)

            formatted_row[column] = convert_value(value)

        formatted_rows.append(formatted_row)

    # 4. Prepare summary information
    row_count = len(formatted_rows)

    # 5. Return structured output
    return {
        "success": True,
        "columns": formatted_columns,
        "rows": formatted_rows,
        "row_count": row_count,
        "truncated": query_result.get("truncated", False),
        "max_rows": query_result.get("max_rows"),
        "table_name": query_result.get("table_name")
    }


def format_results_for_ai(formatted_result):
    """
    Convert formatted SQL results into readable text for the AI.

    This text will later be included in the AI explanation prompt.
    """

    if not isinstance(formatted_result, dict):
        raise ValueError("Formatted result must be a dictionary.")

    if formatted_result.get("success") is not True:
        raise ValueError("Invalid formatted result.")

    columns = formatted_result["columns"]
    rows = formatted_result["rows"]
    row_count = formatted_result["row_count"]

    # 1. Handle empty results
    if row_count == 0:
        return "The query executed successfully but returned no records."

    # 2. Build readable output
    output = []

    output.append(f"Columns: {', '.join(columns)}")
    output.append(f"Number of returned records: {row_count}")

    # 3. Add result rows
    output.append("Query Results:")

    for index, row in enumerate(rows, start=1):

        row_information = ", ".join(
            f"{column}: {row[column]}"
            for column in columns
        )

        output.append(f"Record {index}: {row_information}")

    # 4. Mention truncated results
    if formatted_result.get("truncated"):
        output.append(
            "Note: Results were limited because the maximum row limit was reached."
        )

    return "\n".join(output)
