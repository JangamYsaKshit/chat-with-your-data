
import logging
import re
from datetime import date, datetime
from decimal import Decimal

from backend.dataset_retrieval import (
    get_dataset_by_id,
    get_dataset_columns
)

from backend.dataset_analysis import analyze_dataset


logger = logging.getLogger(__name__)


# --------------------------------------------------
# 1. Validate database table names
# --------------------------------------------------

def validate_table_name(table_name):
    """
    Allow only application-generated dataset table names.
    """

    if not isinstance(table_name, str):
        raise ValueError("Invalid dataset table name.")

    if not re.fullmatch(r"dataset_[0-9a-f]{32}", table_name):
        raise ValueError("Invalid dataset table name.")

    return table_name


# --------------------------------------------------
# 2. Convert profile values into JSON-safe values
# --------------------------------------------------

def make_json_safe(value):
    """
    Convert database and Python values into JSON-safe values.

    This is useful when schema information is later passed
    to the LLM prompt builder.
    """

    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            key: make_json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [
            make_json_safe(item)
            for item in value
        ]

    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return None

    return value


# --------------------------------------------------
# 3. Retrieve dataset schema and profiling information
# --------------------------------------------------

def get_dataset_schema(dataset_id, user_id):
    """
    Retrieve dataset information, column metadata and
    profiling information for an authorized user.

    The returned schema is used by the chatbot's SQL
    generation pipeline.
    """

    # 1. Retrieve dataset metadata and verify ownership.
    dataset = get_dataset_by_id(dataset_id, user_id)

    if dataset is None:
        raise ValueError(
            "Dataset not found or you do not have permission to access it."
        )

    # 2. Retrieve column metadata.
    columns = get_dataset_columns(dataset_id, user_id)

    if not columns:
        raise ValueError(
            "No column information found for this dataset."
        )

    # 3. Validate the database table name.
    table_name = validate_table_name(
        dataset["table_name"]
    )

    # 4. Run dataset profiling.
    #
    # This retrieves actual database statistics rather
    # than relying only on upload-time metadata.
    try:
        dataset_profile = analyze_dataset(
            dataset_id=dataset_id,
            user_id=user_id
        )

    except Exception:
        logger.exception(
            "Dataset profiling failed for dataset ID %s.",
            dataset_id
        )

        raise RuntimeError(
            "Unable to retrieve dataset profiling information."
        ) from None

    # 5. Index profile information by column name.
    profile_columns = dataset_profile.get("columns", [])

    profile_lookup = {
        column["column_name"]: column
        for column in profile_columns
        if isinstance(column, dict)
        and isinstance(column.get("column_name"), str)
    }

    # 6. Prepare column information.
    column_schema = []

    for column in columns:

        column_name = column["column_name"]

        profile = profile_lookup.get(
            column_name,
            {}
        )

        # Keep the existing metadata fields.
        column_information = {
            "column_name": column_name,
            "data_type": column["data_type"],
            "column_position": column["column_position"],
            "missing_values": column["missing_values"],
            "unique_values": column["unique_values"]
        }

        # Add profiling information when available.
        #
        # Raw sample values and category values are
        # deliberately excluded here to reduce the risk
        # of exposing personal data to an external LLM.
        profile_fields = [
            "inferred_data_type",
            "total_rows",
            "non_null_values",
            "missing_percentage",
            "numerical_statistics",
            "boolean_distribution",
            "date_information"
        ]

        for field in profile_fields:

            if field in profile:
                column_information[field] = make_json_safe(
                    profile[field]
                )

        # Use the actual profile counts when available.
        if "missing_values" in profile:
            column_information["profile_missing_values"] = (
                profile["missing_values"]
            )

        if "unique_values" in profile:
            column_information["profile_unique_values"] = (
                profile["unique_values"]
            )

        column_schema.append(
            column_information
        )

    # 7. Prepare complete dataset schema.
    schema = {
        "dataset_id": dataset["dataset_id"],
        "dataset_name": dataset["dataset_name"],
        "table_name": table_name,
        "file_type": dataset["file_type"],
        "total_rows": dataset["total_rows"],
        "total_columns": dataset["total_columns"],
        "columns": column_schema,

        # Dataset-level profiling information.
        "profile_overview": make_json_safe(
            dataset_profile.get("overview", {})
        ),

        "profile_status": dataset_profile.get(
            "status",
            "unknown"
        )
    }

    return schema


# --------------------------------------------------
# 4. Format schema for AI prompts
# --------------------------------------------------

def format_schema_for_prompt(schema):
    """
    Convert dataset schema and profiling information
    into readable text for an AI prompt.

    Raw sample values and category values are not
    included because they may contain personal data.
    """

    formatted_schema = f"""
Dataset Name: {schema.get('dataset_name', 'Unknown')}
Database Table: {schema.get('table_name', 'Unknown')}
Total Rows: {schema.get('total_rows', 0)}
Total Columns: {schema.get('total_columns', 0)}

Dataset Profile:
{schema.get('profile_overview', {})}

Available Columns:
"""

    for column in schema.get("columns", []):

        column_name = column.get(
            "column_name",
            "Unknown"
        )

        data_type = column.get(
            "data_type",
            "Unknown"
        )

        inferred_type = column.get(
            "inferred_data_type",
            "Not detected"
        )

        missing_values = column.get(
            "profile_missing_values",
            column.get("missing_values", 0)
        )

        unique_values = column.get(
            "profile_unique_values",
            column.get("unique_values", 0)
        )

        missing_percentage = column.get(
            "missing_percentage",
            0
        )

        formatted_schema += f"""
Column: {column_name}
- Original Data Type: {data_type}
- Inferred Data Type: {inferred_type}
- Missing Values: {missing_values}
- Missing Percentage: {missing_percentage}%
- Unique Values: {unique_values}
"""

        # Include numerical statistics when available.
        numerical_statistics = column.get(
            "numerical_statistics"
        )

        if numerical_statistics:

            formatted_schema += """
Numerical Statistics:
"""

            for statistic, value in numerical_statistics.items():

                formatted_schema += (
                    f"- {statistic}: {value}\n"
                )

        # Include boolean distribution when available.
        boolean_distribution = column.get(
            "boolean_distribution"
        )

        if boolean_distribution:

            formatted_schema += (
                f"Boolean Distribution: "
                f"{boolean_distribution}\n"
            )

        # Include date information when available.
        date_information = column.get(
            "date_information"
        )

        if date_information:

            formatted_schema += (
                f"Date Information: "
                f"{date_information}\n"
            )

    return formatted_schema
