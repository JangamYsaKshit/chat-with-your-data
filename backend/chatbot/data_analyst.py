
def _get_allowed_column_names(schema):
    """
    Extract trusted column names from the retrieved dataset schema.
    """

    if not isinstance(schema, dict):
        raise ValueError("Invalid dataset schema.")

    columns = schema.get("columns")

    if not isinstance(columns, list) or not columns:
        raise ValueError("Dataset columns are unavailable.")

    allowed_columns = []

    for column in columns:

        if not isinstance(column, dict):
            raise ValueError("Invalid dataset column information.")

        column_name = column.get("column_name")

        if not isinstance(column_name, str) or not column_name.strip():
            raise ValueError("Invalid dataset column information.")

        allowed_columns.append(column_name)

    return allowed_columns
