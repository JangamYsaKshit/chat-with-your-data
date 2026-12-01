
import pytest

from backend.chatbot.query_executor import execute_query


# Existing test dataset
ALLOWED_TABLE = "dataset_8d67d5f3aa4141358f021e01720a844f"


# 1. Test successful query execution
def test_successful_query_execution():
    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE} LIMIT 5",
        "table_name": ALLOWED_TABLE
    }

    result = execute_query(validated_query)

    assert result["success"] is True
    assert isinstance(result["columns"], list)
    assert isinstance(result["rows"], list)
    assert result["row_count"] <= 5
    assert result["truncated"] is False


# 2. Test query returning no records
def test_empty_query_result():
    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE} WHERE Employee_ID = -999",
        "table_name": ALLOWED_TABLE
    }

    result = execute_query(validated_query)

    assert result["success"] is True
    assert result["rows"] == []
    assert result["row_count"] == 0


# 3. Reject query that has not passed validation
def test_reject_unvalidated_query():
    validated_query = {
        "valid": False,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}",
        "table_name": ALLOWED_TABLE
    }

    with pytest.raises(ValueError):
        execute_query(validated_query)


# 4. Reject missing SQL
def test_reject_missing_sql():
    validated_query = {
        "valid": True,
        "table_name": ALLOWED_TABLE
    }

    with pytest.raises(ValueError):
        execute_query(validated_query)


# 5. Reject missing table name
def test_reject_missing_table_name():
    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}"
    }

    with pytest.raises(ValueError):
        execute_query(validated_query)


# 6. Reject invalid input
def test_reject_invalid_input():
    with pytest.raises(ValueError):
        execute_query("SELECT * FROM users")


# 7. Reject database execution errors
def test_database_execution_error():
    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}_invalid",
        "table_name": ALLOWED_TABLE
    }

    with pytest.raises(RuntimeError):
        execute_query(validated_query)


# 8. Test maximum row limit
def test_maximum_row_limit():
    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}",
        "table_name": ALLOWED_TABLE
    }

    result = execute_query(validated_query)

    assert result["row_count"] <= 500
    assert len(result["rows"]) <= 500
