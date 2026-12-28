
import pytest

from backend.chatbot.sql_validator import validate_sql


# --------------------------------------------------
# Test configuration
# --------------------------------------------------

ALLOWED_TABLE = "dataset_8d67d5f3aa4141358f021e01720a844f"

ALLOWED_COLUMNS = [
    "Employee_ID",
    "Employee_Name",
    "Department",
    "Monthly_Salary_EUR",
    "Joining_Date",
]


# Helper function
def validate(sql_query):
    return validate_sql(
        sql_query=sql_query,
        allowed_table=ALLOWED_TABLE,
        allowed_columns=ALLOWED_COLUMNS,
    )


# --------------------------------------------------
# 1. Valid SELECT queries
# --------------------------------------------------

def test_valid_select_query():
    sql_query = f"""
        SELECT AVG(Monthly_Salary_EUR)
        FROM {ALLOWED_TABLE}
    """

    result = validate(sql_query)

    assert result["valid"] is True
    assert result["table_name"] == ALLOWED_TABLE
    assert "SELECT" in result["sql"].upper()


def test_valid_select_all_columns():
    sql_query = f"""
        SELECT *
        FROM {ALLOWED_TABLE}
    """

    result = validate(sql_query)

    assert result["valid"] is True


def test_valid_select_specific_columns():
    sql_query = f"""
        SELECT Employee_ID, Employee_Name
        FROM {ALLOWED_TABLE}
    """

    result = validate(sql_query)

    assert result["valid"] is True


def test_valid_count_query():
    sql_query = f"""
        SELECT COUNT(*)
        FROM {ALLOWED_TABLE}
    """

    result = validate(sql_query)

    assert result["valid"] is True


def test_valid_aggregate_functions():
    sql_query = f"""
        SELECT
            SUM(Monthly_Salary_EUR),
            AVG(Monthly_Salary_EUR),
            MIN(Monthly_Salary_EUR),
            MAX(Monthly_Salary_EUR)
        FROM {ALLOWED_TABLE}
    """

    result = validate(sql_query)

    assert result["valid"] is True


def test_valid_group_by_query():
    sql_query = f"""
        SELECT Department, AVG(Monthly_Salary_EUR)
        FROM {ALLOWED_TABLE}
        GROUP BY Department
    """

    result = validate(sql_query)

    assert result["valid"] is True


def test_valid_order_by_query():
    sql_query = f"""
        SELECT Employee_Name, Monthly_Salary_EUR
        FROM {ALLOWED_TABLE}
        ORDER BY Monthly_Salary_EUR DESC
    """

    result = validate(sql_query)

    assert result["valid"] is True


def test_valid_column_alias():
    sql_query = f"""
        SELECT AVG(Monthly_Salary_EUR) AS average_salary
        FROM {ALLOWED_TABLE}
    """

    result = validate(sql_query)

    assert result["valid"] is True


def test_valid_order_by_alias():
    sql_query = f"""
        SELECT Department, AVG(Monthly_Salary_EUR) AS average_salary
        FROM {ALLOWED_TABLE}
        GROUP BY Department
        ORDER BY average_salary DESC
    """

    result = validate(sql_query)

    assert result["valid"] is True


# --------------------------------------------------
# 2. Invalid column validation
# --------------------------------------------------

def test_reject_nonexistent_column():
    sql_query = f"""
        SELECT Unknown_Column
        FROM {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate(sql_query)


def test_reject_nonexistent_column_in_where():
    sql_query = f"""
        SELECT Employee_Name
        FROM {ALLOWED_TABLE}
        WHERE Unknown_Column = 'John'
    """

    with pytest.raises(ValueError):
        validate(sql_query)


def test_reject_nonexistent_column_in_order_by():
    sql_query = f"""
        SELECT Employee_Name
        FROM {ALLOWED_TABLE}
        ORDER BY Unknown_Column
    """

    with pytest.raises(ValueError):
        validate(sql_query)


# --------------------------------------------------
# 3. Reject data modification queries
# --------------------------------------------------

def test_reject_insert_query():
    sql_query = f"""
        INSERT INTO {ALLOWED_TABLE}
        (Employee_ID)
        VALUES (101)
    """

    with pytest.raises(ValueError):
        validate(sql_query)


def test_reject_update_query():
    sql_query = f"""
        UPDATE {ALLOWED_TABLE}
        SET Monthly_Salary_EUR = 5000
    """

    with pytest.raises(ValueError):
        validate(sql_query)


def test_reject_delete_query():
    sql_query = f"""
        DELETE FROM {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate(sql_query)


def test_reject_drop_query():
    sql_query = f"""
        DROP TABLE {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate(sql_query)


# --------------------------------------------------
# 4. Reject unauthorized tables
# --------------------------------------------------

def test_reject_unauthorized_table():
    sql_query = """
        SELECT *
        FROM users
    """

    with pytest.raises(ValueError):
        validate(sql_query)


def test_reject_multiple_tables():
    sql_query = f"""
        SELECT *
        FROM {ALLOWED_TABLE}
        JOIN users ON users.user_id = 1
    """

    with pytest.raises(ValueError):
        validate(sql_query)


def test_reject_database_qualified_table():
    sql_query = f"""
        SELECT *
        FROM chat_with_your_data.{ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate(sql_query)


# --------------------------------------------------
# 5. Reject unsafe SQL operations
# --------------------------------------------------

def test_reject_sleep_function():
    sql_query = f"""
        SELECT SLEEP(10)
        FROM {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate(sql_query)


def test_reject_select_into():
    sql_query = f"""
        SELECT *
        INTO OUTFILE '/tmp/output.txt'
        FROM {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate(sql_query)


# --------------------------------------------------
# 6. Reject subqueries, CTEs and multiple statements
# --------------------------------------------------

def test_reject_subquery():
    sql_query = f"""
        SELECT *
        FROM {ALLOWED_TABLE}
        WHERE Monthly_Salary_EUR > (
            SELECT AVG(Monthly_Salary_EUR)
            FROM {ALLOWED_TABLE}
        )
    """

    with pytest.raises(ValueError):
        validate(sql_query)


def test_reject_cte():
    sql_query = f"""
        WITH salary_data AS (
            SELECT Monthly_Salary_EUR
            FROM {ALLOWED_TABLE}
        )
        SELECT *
        FROM salary_data
    """

    with pytest.raises(ValueError):
        validate(sql_query)


def test_reject_multiple_statements():
    sql_query = f"""
        SELECT *
        FROM {ALLOWED_TABLE};

        DELETE FROM {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate(sql_query)


# --------------------------------------------------
# 7. Reject invalid input
# --------------------------------------------------

def test_reject_empty_query():
    with pytest.raises(ValueError):
        validate("")


def test_reject_whitespace_query():
    with pytest.raises(ValueError):
        validate("   ")


def test_reject_invalid_table_name():
    sql_query = "SELECT * FROM employees"

    with pytest.raises(ValueError):
        validate_sql(
            sql_query=sql_query,
            allowed_table="employees",
            allowed_columns=ALLOWED_COLUMNS,
        )


def test_reject_invalid_column_configuration():
    sql_query = f"""
        SELECT Employee_Name
        FROM {ALLOWED_TABLE}
    """

    with pytest.raises(ValueError):
        validate_sql(
            sql_query=sql_query,
            allowed_table=ALLOWED_TABLE,
            allowed_columns=[],
        )
