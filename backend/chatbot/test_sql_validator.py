
import pytest

from backend.chatbot.sql_validator import validate_sql


# Test dataset table
ALLOWED_TABLE = "dataset_8d67d5f3aa4141358f021e01720a844f"


# 1. Valid SELECT query
def test_valid_select_query():
    sql_query = f"""
        SELECT AVG(Monthly_Salary_EUR)
        FROM {ALLOWED_TABLE}
    """

    result = validate_sql(sql_query, ALLOWED_TABLE)

    assert result["valid"] is True
    assert result["table_name"] == ALLOWED_TABLE
    assert "SELECT" in result["sql"].upper()


# 2. Reject INSERT query
def test_reject_insert_query():
    sql_query = f"""
        INSERT INTO {ALLOWED_TABLE}
        (Employee_ID)
        VALUES (101)
    """

    with pytest.raises(ValueError):
        validate_sql(sql_query, ALLOWED_TABLE)


# 3. Reject UPDATE query
def test_reject_update_query():
    sql_query = f"""
        UPDATE {ALLOWED_TABLE}
        SET Monthly_Salary_EUR = 5000
    """

    with pytest.raises(ValueError):
        validate_sql(sql_query, ALLOWED_TABLE)


# 4. Reject DELETE query
def test_reject_delete_query():
    sql_query = f"""
        DELETE FROM {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate_sql(sql_query, ALLOWED_TABLE)


# 5. Reject DROP query
def test_reject_drop_query():
    sql_query = f"""
        DROP TABLE {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate_sql(sql_query, ALLOWED_TABLE)


# 6. Reject unauthorized table
def test_reject_unauthorized_table():
    sql_query = """
        SELECT * FROM users
    """

    with pytest.raises(ValueError):
        validate_sql(sql_query, ALLOWED_TABLE)


# 7. Reject multiple SQL statements
def test_reject_multiple_statements():
    sql_query = f"""
        SELECT * FROM {ALLOWED_TABLE};
        DELETE FROM {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate_sql(sql_query, ALLOWED_TABLE)


# 8. Reject empty SQL query
def test_reject_empty_query():
    with pytest.raises(ValueError):
        validate_sql("", ALLOWED_TABLE)


# 9. Reject invalid table name
def test_reject_invalid_table_name():
    sql_query = "SELECT * FROM employees"

    with pytest.raises(ValueError):
        validate_sql(sql_query, "employees")


# 10. Reject dangerous SLEEP function
def test_reject_sleep_function():
    sql_query = f"""
        SELECT SLEEP(10)
        FROM {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate_sql(sql_query, ALLOWED_TABLE)


# 11. Reject SELECT INTO
def test_reject_select_into():
    sql_query = f"""
        SELECT *
        INTO OUTFILE '/tmp/output.txt'
        FROM {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate_sql(sql_query, ALLOWED_TABLE)


# 12. Reject query accessing multiple tables
def test_reject_multiple_tables():
    sql_query = f"""
        SELECT *
        FROM {ALLOWED_TABLE}
        JOIN users ON users.user_id = 1
    """

    with pytest.raises(ValueError):
        validate_sql(sql_query, ALLOWED_TABLE)


# 13. Reject database-qualified table
def test_reject_database_qualified_table():
    sql_query = f"""
        SELECT *
        FROM chat_with_your_data.{ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate_sql(sql_query, ALLOWED_TABLE)


# Run tests using pytest from the terminal.
