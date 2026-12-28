
import logging
import re

import sqlglot
from sqlglot import exp


logger = logging.getLogger(__name__)

TABLE_NAME_PATTERN = re.compile(
    r"^dataset_[0-9a-f]{32}$"
)

MAX_SQL_LENGTH = 10000

BLOCKED_FUNCTIONS = {
    "SLEEP",
    "BENCHMARK",
    "LOAD_FILE",
    "GET_LOCK",
    "RELEASE_LOCK",
    "IS_FREE_LOCK",
    "IS_USED_LOCK",
    "MASTER_POS_WAIT",
    "WAIT_FOR_EXECUTED_GTID_SET",
}

BLOCKED_NODE_TYPES = {
    "into",
    "lock",
    "outfile",
    "dumpfile",
    "command",
    "transaction",
    "commit",
    "rollback",
    "insert",
    "update",
    "delete",
    "create",
    "drop",
    "alter",
    "grant",
    "revoke",
    "set",
    "truncate",
    "replace",
    "merge",
    "call",
    "execute",
    "prepare",
    "deallocate",
    "use",
    "pragma",
    "vacuum",
    "attach",
    "detach",
}


def _normalize_allowed_columns(allowed_columns):
    """
    Normalize trusted dataset column metadata into a set of names.

    Accepts:
        ["customer_id", "country"]

    Or:
        [
            {"column_name": "customer_id"},
            {"column_name": "country"}
        ]
    """

    if not isinstance(allowed_columns, (list, tuple, set)):
        raise ValueError("Invalid dataset column information.")

    normalized_columns = {}

    for column in allowed_columns:

        if isinstance(column, dict):
            column_name = column.get("column_name")

        else:
            column_name = column

        if (
            not isinstance(column_name, str)
            or not column_name.strip()
        ):
            raise ValueError("Invalid dataset column information.")

        clean_name = column_name.strip()
        lookup_name = clean_name.casefold()

        if lookup_name in normalized_columns:
            raise ValueError(
                "Dataset contains ambiguous column names."
            )

        normalized_columns[lookup_name] = clean_name

    if not normalized_columns:
        raise ValueError(
            "No valid dataset columns were provided."
        )

    return normalized_columns


def _get_select_aliases(parsed_query):
    """
    Retrieve aliases defined in the SELECT projection.

    These aliases may legitimately appear in clauses such as
    ORDER BY, GROUP BY and HAVING.
    """

    aliases = set()

    for projection in parsed_query.expressions:

        if isinstance(projection, exp.Alias):

            alias_name = projection.alias

            if isinstance(alias_name, str) and alias_name.strip():
                aliases.add(alias_name.casefold())

    return aliases


def _validate_table(parsed_query, allowed_table):
    """
    Ensure exactly one authorized dataset table is referenced.
    """

    tables = list(parsed_query.find_all(exp.Table))

    if len(tables) != 1:
        raise ValueError(
            "The query must reference exactly one dataset table."
        )

    table = tables[0]

    if table.db or table.catalog:
        raise ValueError(
            "Database-qualified table names are not allowed."
        )

    if table.name.casefold() != allowed_table.casefold():
        raise ValueError(
            "The query references an unauthorized dataset table."
        )

    # When a table alias is defined, MySQL requires references
    # to use that alias instead of the original table name.
    table_alias = table.alias

    if table_alias:
        allowed_qualifiers = {table_alias.casefold()}

    else:
        allowed_qualifiers = {allowed_table.casefold()}

    return allowed_qualifiers


def _validate_columns(
    parsed_query,
    allowed_columns,
    allowed_qualifiers
):
    """
    Verify every referenced column against trusted dataset metadata.

    Table-qualified references must use the authorized table
    name or its declared alias.
    """

    column_aliases = _get_select_aliases(parsed_query)

    for column in parsed_query.find_all(exp.Column):

        column_name = column.name

        # COUNT(*) and SELECT * are permitted.
        if column_name == "*":
            continue

        # Reject database-qualified column references.
        if column.db or column.catalog:
            raise ValueError(
                "Database-qualified column references are not allowed."
            )

        # Validate table-qualified column references.
        table_qualifier = column.table

        if table_qualifier:

            if table_qualifier.casefold() not in allowed_qualifiers:
                raise ValueError(
                    "The query references an unauthorized table."
                )

        normalized_name = column_name.casefold()

        # Accept actual dataset columns and SELECT aliases.
        if (
            normalized_name not in allowed_columns
            and normalized_name not in column_aliases
        ):
            raise ValueError(
                f"The column '{column_name}' does not exist "
                "in the selected dataset."
            )


def _validate_functions(parsed_query):
    """
    Reject known dangerous SQL functions.
    """

    for function in parsed_query.find_all(exp.Func):

        function_name = function.sql_name().upper()

        if function_name == "ANONYMOUS":
            function_name = function.name.upper()

        if function_name in BLOCKED_FUNCTIONS:
            raise ValueError(
                f"The SQL function '{function_name}' is not allowed."
            )


def validate_sql(
    sql_query,
    allowed_table,
    allowed_columns
):
    """
    Validate an AI-generated SQL query.

    Security restrictions:

    - Exactly one SQL statement.
    - SELECT statements only.
    - Exactly one authorized dataset table.
    - Only actual dataset columns and SELECT aliases.
    - No CTEs.
    - No nested SELECT statements or subqueries.
    - No JOIN operations.
    - No database-qualified table or column references.
    - No known dangerous SQL functions.
    - No blocked SQL operations.
    """

    # 1. Validate SQL input.
    if not isinstance(sql_query, str) or not sql_query.strip():
        raise ValueError("SQL query cannot be empty.")

    if len(sql_query) > MAX_SQL_LENGTH:
        raise ValueError("SQL query exceeds the maximum allowed length.")

    # 2. Validate trusted table name.
    if not isinstance(allowed_table, str):
        raise ValueError("Invalid dataset table name.")

    if not TABLE_NAME_PATTERN.fullmatch(allowed_table):
        raise ValueError("Invalid dataset table name.")

    # 3. Normalize trusted dataset columns.
    normalized_columns = _normalize_allowed_columns(
        allowed_columns
    )

    # 4. Parse SQL using the MySQL dialect.
    try:

        parsed_queries = sqlglot.parse(
            sql_query,
            read="mysql"
        )

    except sqlglot.errors.ParseError as error:

        logger.warning("SQL parsing failed.")

        raise ValueError(
            "Invalid SQL syntax."
        ) from error

    parsed_queries = [
        query for query in parsed_queries
        if query is not None
    ]

    # 5. Only one SQL statement is allowed.
    if len(parsed_queries) != 1:
        raise ValueError(
            "Only one SQL statement is allowed."
        )

    parsed_query = parsed_queries[0]

    # 6. Only SELECT statements are allowed.
    if not isinstance(parsed_query, exp.Select):
        raise ValueError(
            "Only SELECT queries are allowed."
        )

    # 7. Reject CTEs.
    if parsed_query.args.get("with_") is not None:
        raise ValueError(
            "Common Table Expressions are not allowed."
        )

    # 8. Reject nested SELECT statements.
    select_nodes = list(
        parsed_query.find_all(exp.Select)
    )

    if len(select_nodes) != 1:
        raise ValueError(
            "Nested SQL queries are not allowed."
        )

    if list(parsed_query.find_all(exp.Subquery)):
        raise ValueError(
            "Subqueries are not allowed."
        )

    # 9. Reject JOIN operations.
    if parsed_query.args.get("joins"):
        raise ValueError(
            "JOIN operations are not allowed."
        )

    # 10. Validate the authorized dataset table.
    allowed_qualifiers = _validate_table(
        parsed_query,
        allowed_table
    )

    # 11. Validate referenced dataset columns.
    _validate_columns(
        parsed_query,
        normalized_columns,
        allowed_qualifiers
    )

    # 12. Reject blocked SQL constructs.
    for node in parsed_query.walk():

        node_type = node.__class__.__name__.lower()

        if node_type in BLOCKED_NODE_TYPES:
            raise ValueError(
                "The query contains an unsupported SQL operation."
            )

    # 13. Validate SQL functions.
    _validate_functions(parsed_query)

    # 14. Normalize SQL before returning it.
    normalized_sql = parsed_query.sql(
        dialect="mysql"
    )

    return {
        "valid": True,
        "sql": normalized_sql,
        "table_name": allowed_table
    }
