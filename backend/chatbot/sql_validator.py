
import logging
import re

import sqlglot
from sqlglot import exp


logger = logging.getLogger(__name__)

TABLE_NAME_PATTERN = re.compile(r"^dataset_[0-9a-f]{32}$")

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
}


def validate_sql(sql_query, allowed_table):
    """
    Validate an AI-generated SQL query.

    Only one SELECT statement against the selected dataset table
    is permitted. Nested queries and joins are not supported.
    """

    if not isinstance(sql_query, str) or not sql_query.strip():
        raise ValueError("SQL query cannot be empty.")

    if not isinstance(allowed_table, str):
        raise ValueError("Invalid dataset table name.")

    if not TABLE_NAME_PATTERN.fullmatch(allowed_table):
        raise ValueError("Invalid dataset table name.")

    try:
        parsed_queries = sqlglot.parse(
            sql_query,
            read="mysql"
        )

    except sqlglot.errors.ParseError as error:
        logger.warning("SQL parsing failed.")
        raise ValueError("Invalid SQL syntax.") from error

    parsed_queries = [
        query for query in parsed_queries
        if query is not None
    ]

    if len(parsed_queries) != 1:
        raise ValueError("Only one SQL statement is allowed.")

    parsed_query = parsed_queries[0]

    if not isinstance(parsed_query, exp.Select):
        raise ValueError("Only SELECT queries are allowed.")

    # Reject CTEs.
    if parsed_query.args.get("with_") is not None:
        raise ValueError("Common Table Expressions are not allowed.")

    # Reject nested SELECT statements and subqueries.
    select_nodes = list(parsed_query.find_all(exp.Select))

    if len(select_nodes) != 1:
        raise ValueError("Nested SQL queries are not allowed.")

    if list(parsed_query.find_all(exp.Subquery)):
        raise ValueError("Subqueries are not allowed.")

    # Reject JOIN operations.
    if parsed_query.args.get("joins"):
        raise ValueError("JOIN operations are not allowed.")

    # Exactly one table must be referenced.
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

    if table.name.lower() != allowed_table.lower():
        raise ValueError(
            "The query references an unauthorized dataset table."
        )

    # Reject dangerous SQL constructs.
    for node in parsed_query.walk():
        node_type = node.__class__.__name__.lower()

        if node_type in BLOCKED_NODE_TYPES:
            raise ValueError(
                "The query contains an unsupported SQL operation."
            )

    # Check SQL functions.
    for function in parsed_query.find_all(exp.Func):

        function_name = function.sql_name().upper()

        if function_name == "ANONYMOUS":
            function_name = function.name.upper()

        if function_name in BLOCKED_FUNCTIONS:
            raise ValueError(
                f"The SQL function '{function_name}' is not allowed."
            )

    normalized_sql = parsed_query.sql(dialect="mysql")

    return {
        "valid": True,
        "sql": normalized_sql,
        "table_name": allowed_table
    }
