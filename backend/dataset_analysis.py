
import re
from datetime import datetime
from decimal import Decimal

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
SAMPLE_VALUES_LIMIT = 5

NUMERIC_DATA_TYPES = (
    "int",
    "uint",
    "float",
    "decimal",
    "numeric"
)

BOOLEAN_VALUES = {
    "true",
    "false",
    "yes",
    "no",
    "y",
    "n",
    "1",
    "0"
}

DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y-%m-%d %H:%M:%S",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%m/%d/%Y",
    "%Y/%m/%d",
    "%d.%m.%Y",
    "%Y-%m-%dT%H:%M:%S"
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
# 3. Data type detection helpers
# ==========================================

def clean_sample_value(value):
    """Convert database values into safe, readable sample values."""

    if value is None:
        return None

    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, datetime):
        return value.isoformat()

    return str(value)


def is_boolean_column(sample_values, unique_values):
    """
    Detect boolean-like columns.

    Detection is considered reliable only when all distinct
    values can be inspected.
    """

    if not sample_values or unique_values > SAMPLE_VALUES_LIMIT:
        return False

    normalized_values = {
        str(value).strip().lower()
        for value in sample_values
        if value is not None
    }

    return (
        bool(normalized_values)
        and normalized_values.issubset(BOOLEAN_VALUES)
    )


def is_date_value(value):
    """Check whether a value matches a supported date format."""

    if value is None:
        return False

    if isinstance(value, (datetime,)):
        return True

    value = str(value).strip()

    if not value:
        return False

    for date_format in DATE_FORMATS:
        try:
            datetime.strptime(value, date_format)
            return True
        except ValueError:
            continue

    return False


def is_date_column(sample_values, unique_values):
    """
    Detect date-like columns using sample values.

    Detection is conservative: all inspected values must
    match supported date formats.
    """

    if not sample_values or unique_values > SAMPLE_VALUES_LIMIT:
        return False

    return all(
        is_date_value(value)
        for value in sample_values
        if value is not None
    )


# ==========================================
# 4. Numeric SQL expression helpers
# ==========================================

def get_numeric_expression(quoted_name, native_numeric):
    """
    Build a safe SQL expression for numeric profiling.

    Handles numeric strings containing common currency
    symbols, commas and whitespace.

    Examples:
        1299.50
        1,299.50
        €1,299.50
        $99.99
    """

    if native_numeric:
        return quoted_name, f"{quoted_name} IS NOT NULL"

    cleaned_value = f"""
        REGEXP_REPLACE(
            TRIM(CAST({quoted_name} AS CHAR)),
            '[€£$¥,[:space:]]',
            ''
        )
    """

    valid_numeric = f"""
        {quoted_name} IS NOT NULL
        AND TRIM(CAST({quoted_name} AS CHAR)) <> ''
        AND {cleaned_value} REGEXP '^[+-]?[0-9]+([.][0-9]+)?$'
    """

    numeric_expression = (
        f"CAST({cleaned_value} AS DECIMAL(30, 10))"
    )

    return numeric_expression, valid_numeric


# ==========================================
# 5. Analyze one dataset
# ==========================================

def analyze_dataset(dataset_id, user_id):

    # --------------------------------------
    # A. Validate IDs
    # --------------------------------------

    if (
        not isinstance(dataset_id, int)
        or isinstance(dataset_id, bool)
        or dataset_id <= 0
    ):
        raise ValueError("A valid dataset_id is required.")

    if (
        not isinstance(user_id, int)
        or isinstance(user_id, bool)
        or user_id <= 0
    ):
        raise ValueError("A valid user_id is required.")

    # --------------------------------------
    # B. Verify dataset ownership
    # --------------------------------------

    dataset = get_dataset_by_id(
        dataset_id=dataset_id,
        user_id=user_id
    )

    if dataset is None:
        raise ValueError(
            "Dataset not found or you do not have permission "
            "to access it."
        )

    table_name = validate_table_name(dataset["table_name"])

    # --------------------------------------
    # C. Retrieve column metadata
    # --------------------------------------

    columns = get_dataset_columns(
        dataset_id=dataset_id,
        user_id=user_id
    )

    if not columns:
        raise ValueError(
            "No column information found for this dataset."
        )

    quoted_columns = []

    for column in columns:

        column_name = column["column_name"]
        data_type = column["data_type"]

        quoted_columns.append({
            "column_name": column_name,
            "quoted_name": quote_column_name(column_name),
            "data_type": data_type
        })

    # --------------------------------------
    # D. Initialize analysis
    # --------------------------------------

    column_analysis = []

    row_query = text(
        f"SELECT COUNT(*) AS actual_rows FROM `{table_name}`"
    )

    # Reuse a single connection.
    with engine.connect() as connection:

        actual_rows = int(
            connection.execute(row_query).scalar_one()
        )

        # ==================================
        # E. Analyze every column
        # ==================================

        for column in quoted_columns:

            column_name = column["column_name"]
            quoted_name = column["quoted_name"]
            data_type = column["data_type"]

            native_numeric = is_numeric_column(data_type)

            # ----------------------------------
            # 1. Build numeric expressions
            # ----------------------------------

            numeric_expression, valid_numeric = (
                get_numeric_expression(
                    quoted_name,
                    native_numeric
                )
            )

            # ----------------------------------
            # 2. Combined column profile
            # ----------------------------------

            profile_query = text(f"""
                SELECT

                    COUNT(*) AS total_rows,

                    SUM(
                        CASE
                            WHEN {quoted_name} IS NULL
                                 OR TRIM(
                                     CAST({quoted_name} AS CHAR)
                                 ) = ''
                            THEN 1
                            ELSE 0
                        END
                    ) AS missing_values,

                    COUNT(
                        DISTINCT NULLIF(
                            TRIM(CAST({quoted_name} AS CHAR)),
                            ''
                        )
                    ) AS unique_values,

                    SUM(
                        CASE
                            WHEN {valid_numeric}
                            THEN 1
                            ELSE 0
                        END
                    ) AS valid_numeric_values,

                    MIN(
                        CASE
                            WHEN {valid_numeric}
                            THEN {numeric_expression}
                        END
                    ) AS numeric_minimum,

                    MAX(
                        CASE
                            WHEN {valid_numeric}
                            THEN {numeric_expression}
                        END
                    ) AS numeric_maximum,

                    AVG(
                        CASE
                            WHEN {valid_numeric}
                            THEN {numeric_expression}
                        END
                    ) AS numeric_mean,

                    STDDEV_POP(
                        CASE
                            WHEN {valid_numeric}
                            THEN {numeric_expression}
                        END
                    ) AS numeric_standard_deviation

                FROM `{table_name}`
            """)

            profile = connection.execute(
                profile_query
            ).mappings().one()

            total_rows = int(profile["total_rows"] or 0)

            missing_values = int(
                profile["missing_values"] or 0
            )

            unique_values = int(
                profile["unique_values"] or 0
            )

            valid_numeric_values = int(
                profile["valid_numeric_values"] or 0
            )

            non_missing_values = total_rows - missing_values

            missing_percentage = (
                (missing_values / total_rows) * 100
                if total_rows > 0 else 0
            )

            # ----------------------------------
            # 3. Retrieve distinct sample values
            # ----------------------------------

            sample_query = text(f"""
                SELECT DISTINCT
                    {quoted_name} AS sample_value

                FROM `{table_name}`

                WHERE {quoted_name} IS NOT NULL
                  AND TRIM(
                      CAST({quoted_name} AS CHAR)
                  ) <> ''

                LIMIT :sample_limit
            """)

            sample_results = connection.execute(
                sample_query,
                {"sample_limit": SAMPLE_VALUES_LIMIT}
            ).mappings().all()

            sample_values = [
                clean_sample_value(row["sample_value"])
                for row in sample_results
            ]

            # ----------------------------------
            # 4. Infer data type
            # ----------------------------------

            inferred_data_type = "categorical"

            if native_numeric:
                inferred_data_type = "numeric"

            elif is_boolean_column(
                sample_values,
                unique_values
            ):
                inferred_data_type = "boolean"

            elif is_date_column(
                sample_values,
                unique_values
            ):
                inferred_data_type = "date"

            elif (
                non_missing_values > 0
                and valid_numeric_values == non_missing_values
            ):
                inferred_data_type = "numeric"

            # ----------------------------------
            # 5. Build column result
            # ----------------------------------

            column_result = {

                "column_name": column_name,

                "data_type": data_type,

                "inferred_data_type": inferred_data_type,

                "total_rows": total_rows,

                "non_null_values": non_missing_values,

                "missing_values": missing_values,

                "missing_percentage": round(
                    missing_percentage,
                    2
                ),

                "unique_values": unique_values,

                "sample_values": sample_values
            }

            # ==================================
            # F. Numerical statistics
            # ==================================

            if inferred_data_type == "numeric":

                minimum = profile["numeric_minimum"]
                maximum = profile["numeric_maximum"]
                mean = profile["numeric_mean"]

                standard_deviation = profile[
                    "numeric_standard_deviation"
                ]

                column_result["numerical_statistics"] = {

                    "minimum": minimum,

                    "maximum": maximum,

                    "mean": mean,

                    "standard_deviation": standard_deviation,

                    "valid_numeric_values": valid_numeric_values,

                    "invalid_numeric_values": (
                        non_missing_values - valid_numeric_values
                    )
                }

            # ==================================
            # G. Boolean statistics
            # ==================================

            elif inferred_data_type == "boolean":

                boolean_query = text(f"""
                    SELECT
                        LOWER(
                            TRIM(CAST({quoted_name} AS CHAR))
                        ) AS boolean_value,

                        COUNT(*) AS value_count

                    FROM `{table_name}`

                    WHERE {quoted_name} IS NOT NULL
                      AND TRIM(
                          CAST({quoted_name} AS CHAR)
                      ) <> ''

                    GROUP BY boolean_value

                    ORDER BY value_count DESC
                """)

                boolean_results = connection.execute(
                    boolean_query
                ).mappings().all()

                column_result["boolean_distribution"] = [
                    {
                        "value": row["boolean_value"],
                        "count": int(row["value_count"])
                    }
                    for row in boolean_results
                ]

            # ==================================
            # H. Date information
            # ==================================

            elif inferred_data_type == "date":

                column_result["date_information"] = {
                    "detected": True,
                    "sample_formats": sample_values
                }

            # ==================================
            # I. Categorical distribution
            # ==================================

            else:

                category_query = text(f"""
                    SELECT
                        {quoted_name} AS category,

                        COUNT(*) AS value_count

                    FROM `{table_name}`

                    WHERE {quoted_name} IS NOT NULL
                      AND TRIM(
                          CAST({quoted_name} AS CHAR)
                      ) <> ''

                    GROUP BY {quoted_name}

                    ORDER BY value_count DESC

                    LIMIT :category_limit
                """)

                category_results = connection.execute(
                    category_query,
                    {
                        "category_limit": TOP_CATEGORIES_LIMIT
                    }
                ).mappings().all()

                column_result["top_values"] = [
                    {
                        "value": clean_sample_value(row["category"]),
                        "count": int(row["value_count"])
                    }
                    for row in category_results
                ]

            column_analysis.append(column_result)

    # ======================================
    # 6. Return complete analysis
    # ======================================

    stored_rows = int(dataset["total_rows"] or 0)

    return {

        "dataset_id": dataset["dataset_id"],

        "dataset_name": dataset["dataset_name"],

        "table_name": table_name,

        "overview": {

            "stored_rows": stored_rows,

            "actual_rows": actual_rows,

            "total_columns": len(columns),

            "row_count_matches": stored_rows == actual_rows
        },

        "columns": column_analysis,

        "status": "success"
    }
