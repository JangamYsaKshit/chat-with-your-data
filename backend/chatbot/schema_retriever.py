
import re

from backend.dataset_retrieval import (
    get_dataset_by_id,
    get_dataset_columns
)


def get_dataset_schema(dataset_id, user_id):
    """
    Retrieve dataset information and column schema
    for an authorized user.
    """

    # 1. Retrieve dataset metadata and verify ownership
    dataset = get_dataset_by_id(dataset_id, user_id)

    if dataset is None:
        raise ValueError(
            "Dataset not found or you do not have permission to access it."
        )

    # 2. Retrieve column metadata
    columns = get_dataset_columns(dataset_id, user_id)

    if not columns:
        raise ValueError("No column information found for this dataset.")

    # 3. Validate the database table name
    table_name = dataset["table_name"]

    if not re.fullmatch(r"dataset_[0-9a-f]{32}", table_name):
        raise ValueError("Invalid dataset table name.")

    # 4. Prepare column information
    column_schema = []

    for column in columns:
        column_schema.append({
            "column_name": column["column_name"],
            "data_type": column["data_type"],
            "column_position": column["column_position"],
            "missing_values": column["missing_values"],
            "unique_values": column["unique_values"]
        })

    # 5. Prepare complete dataset schema
    schema = {
        "dataset_id": dataset["dataset_id"],
        "dataset_name": dataset["dataset_name"],
        "table_name": table_name,
        "file_type": dataset["file_type"],
        "total_rows": dataset["total_rows"],
        "total_columns": dataset["total_columns"],
        "columns": column_schema
    }

    return schema


def format_schema_for_prompt(schema):
    """
    Convert dataset schema into readable text
    for the AI prompt builder.
    """

    formatted_schema = f"""
Dataset Name: {schema['dataset_name']}
Database Table: {schema['table_name']}
Total Rows: {schema['total_rows']}
Total Columns: {schema['total_columns']}

Available Columns:
"""

    for column in schema["columns"]:
        formatted_schema += (
            f"- {column['column_name']} "
            f"({column['data_type']})\n"
        )

    return formatted_schema
