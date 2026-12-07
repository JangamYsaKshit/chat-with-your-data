
import re

from sqlalchemy import text

from backend.db_connection import engine
from backend.dataset_retrieval import (
    get_dataset_by_id,
    get_dataset_columns
)


# ==========================================
# 1. Configuration
# ==========================================

TOP_CATEGORIES_LIMIT = 10

NUMERIC_DATA_TYPES = (
    "int",
    "uint",
    "float"
)


# ==========================================
# 2. Validate SQL identifiers
# ==========================================

def quote_column_name(column_name):
    """Safely quote a column name for MySQL."""

    if (
        not isinstance(column_name, str)
        or not column_name
        or len(column_name) > 64
        or "\x00" in column_name
    ):
        raise ValueError("Invalid column name.")

    escaped_name = column_name.replace("`", "``")

    return f"`{escaped_name}`"


def validate_table_name(table_name):
    """Validate internally generated dataset table names."""

    if not isinstance(table_name, str):
        raise ValueError("Invalid dataset table name.")

    if not re.fullmatch(r"dataset_[0-9a-f]{32}", table_name):
        raise ValueError("Invalid dataset table name.")

    return table_name


def is_numeric_column(data_type):
    """Check whether a stored Pandas data type is numeric."""

    if not isinstance(data_type, str):
        return False

    return data_type.lower().startswith(NUMERIC_DATA_TYPES)


# ==========================================
# 3. Analyze one dataset
# ==========================================

def analyze_dataset(dataset_id, user_id):

    # Validate dataset ID
    if (
        not isinstance(dataset_id, int)
        or isinstance(dataset_id, bool)
        or dataset_id <= 0
    ):
        raise ValueError("A valid dataset_id is required.")

    # Validate user ID
    if (
        not isinstance(user_id, int)
        or isinstance(user_id, bool)
        or user_id <= 0
    ):
        raise ValueError("A valid user_id is required.")

    # Verify dataset ownership
    dataset = get_dataset_by_id(
        dataset_id=dataset_id,
        user_id=user_id
    )

    if dataset is None:
        raise ValueError(
            "Dataset not found or you do not have permission to access it."
        )

    # Validate trusted table name
    table_name = validate_table_name(dataset["table_name"])

    # Retrieve column metadata
    columns = get_dataset_columns(
        dataset_id=dataset_id,
        user_id=user_id
    )

    if not columns:
        raise ValueError("No column information found for this dataset.")

    # Validate and quote column names
    quoted_columns = []

    for column in columns:

        column_name = column["column_name"]

        quoted_columns.append({
            "column_name": column_name,
            "quoted_name": quote_column_name(column_name),
            "data_type": column["data_type"]
        })

    # ======================================
    # A. Actual row count
    # ======================================

    row_query = text(
        f"SELECT COUNT(*) AS actual_rows FROM `{table_name}`"
    )

    column_analysis = []

    # Reuse one database connection for all analysis queries.
    with engine.connect() as connection:

        actual_rows = connection.execute(
            row_query
        ).scalar_one()

        # ======================================
        # B. Analyze every column
        # ======================================

        for column in quoted_columns:

            column_name = column["column_name"]
            quoted_name = column["quoted_name"]
            data_type = column["data_type"]

            # Missing and unique values
            profile_query = text(f"""
                SELECT
                    COUNT(*) AS total_rows,
                    COUNT({quoted_name}) AS non_null_values,
                    COUNT(DISTINCT {quoted_name}) AS unique_values
                FROM `{table_name}`
            """)

            profile = connection.execute(
                profile_query
            ).mappings().one()

            total_rows = int(profile["total_rows"])
            non_null_values = int(profile["non_null_values"])
            unique_values = int(profile["unique_values"])

            missing_values = total_rows - non_null_values

            missing_percentage = (
                (missing_values / total_rows) * 100
                if total_rows > 0 else 0
            )

            # Column profile
            column_result = {
                "column_name": column_name,
                "data_type": data_type,
                "total_rows": total_rows,
                "non_null_values": non_null_values,
                "missing_values": missing_values,
                "missing_percentage": round(missing_percentage, 2),
                "unique_values": unique_values
            }

            # ==================================
            # C. Numerical statistics
            # ==================================

            if is_numeric_column(data_type):

                numeric_query = text(f"""
                    SELECT
                        MIN({quoted_name}) AS minimum,
                        MAX({quoted_name}) AS maximum,
                        AVG({quoted_name}) AS mean,
                        STDDEV_POP({quoted_name}) AS standard_deviation
                    FROM `{table_name}`
                """)

                numeric_result = connection.execute(
                    numeric_query
                ).mappings().one()

                column_result["numerical_statistics"] = {
                    "minimum": numeric_result["minimum"],
                    "maximum": numeric_result["maximum"],
                    "mean": numeric_result["mean"],
                    "standard_deviation": numeric_result[
                        "standard_deviation"
                    ]
                }

            # ==================================
            # D. Categorical value distribution
            # ==================================

            else:

                category_query = text(f"""
                    SELECT
                        {quoted_name} AS category,
                        COUNT(*) AS value_count
                    FROM `{table_name}`
                    WHERE {quoted_name} IS NOT NULL
                    GROUP BY {quoted_name}
                    ORDER BY value_count DESC
                    LIMIT :category_limit
                """)

                category_results = connection.execute(
                    category_query,
                    {"category_limit": TOP_CATEGORIES_LIMIT}
                ).mappings().all()

                column_result["top_values"] = [
                    {
                        "value": row["category"],
                        "count": int(row["value_count"])
                    }
                    for row in category_results
                ]

            column_analysis.append(column_result)

    # ======================================
    # 4. Return complete analysis
    # ======================================

    stored_rows = int(dataset["total_rows"] or 0)

    return {
        "dataset_id": dataset["dataset_id"],
        "dataset_name": dataset["dataset_name"],
        "table_name": table_name,

        "overview": {
            "stored_rows": stored_rows,
            "actual_rows": int(actual_rows),
            "total_columns": len(columns),
            "row_count_matches": stored_rows == actual_rows
        },

        "columns": column_analysis,

        "status": "success"
    }
