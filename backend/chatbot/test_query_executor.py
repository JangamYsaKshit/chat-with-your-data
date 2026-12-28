
import pytest

from sqlalchemy.exc import SQLAlchemyError

from backend.chatbot import query_executor


# --------------------------------------------------
# Test configuration
# --------------------------------------------------

DATASET_ID = 1
USER_ID = 1

ALLOWED_TABLE = "dataset_8d67d5f3aa4141358f021e01720a844f"

ALLOWED_COLUMNS = [
    "Employee_ID",
    "Employee_Name",
    "Department",
    "Monthly_Salary_EUR",
]


# --------------------------------------------------
# Mock database objects
# --------------------------------------------------

class FakeRow:
    def __init__(self, values):
        self._mapping = values


class FakeResult:
    def __init__(self, rows=None, columns=None):
        self.rows = rows or []
        self.columns = columns or []
        self.closed = False

    def keys(self):
        return self.columns

    def fetchmany(self, size):
        return self.rows[:size]

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, result=None, error=None):
        self.result = result or FakeResult()
        self.error = error

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, statement):
        if self.error:
            raise self.error

        return self.result


class FakeEngine:
    def __init__(self, connection):
        self.connection = connection

    def connect(self):
        return self.connection


# --------------------------------------------------
# Shared fixtures
# --------------------------------------------------

@pytest.fixture
def mock_dataset(monkeypatch):
    dataset = {
        "dataset_id": DATASET_ID,
        "user_id": USER_ID,
        "dataset_name": "Employee Dataset",
        "table_name": ALLOWED_TABLE,
    }

    columns = [
        {"column_name": column}
        for column in ALLOWED_COLUMNS
    ]

    monkeypatch.setattr(
        query_executor,
        "get_dataset_by_id",
        lambda dataset_id, user_id: dataset
        if dataset_id == DATASET_ID and user_id == USER_ID
        else None,
    )

    monkeypatch.setattr(
        query_executor,
        "get_dataset_columns",
        lambda dataset_id, user_id: columns
        if dataset_id == DATASET_ID and user_id == USER_ID
        else [],
    )


def setup_fake_database(
    monkeypatch,
    rows=None,
    columns=None,
    error=None,
):
    result = FakeResult(
        rows=rows,
        columns=columns or [
            "Employee_ID",
            "Employee_Name",
        ],
    )

    connection = FakeConnection(
        result=result,
        error=error,
    )

    monkeypatch.setattr(
        query_executor,
        "engine",
        FakeEngine(connection),
    )

    return result


# --------------------------------------------------
# 1. Successful query execution
# --------------------------------------------------

def test_successful_query_execution(monkeypatch, mock_dataset):
    rows = [
        FakeRow({
            "Employee_ID": 1,
            "Employee_Name": "John",
        }),
        FakeRow({
            "Employee_ID": 2,
            "Employee_Name": "Sarah",
        }),
    ]

    fake_result = setup_fake_database(
        monkeypatch,
        rows=rows,
    )

    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE} LIMIT 5",
        "table_name": ALLOWED_TABLE,
    }

    result = query_executor.execute_query(
        validated_query,
        DATASET_ID,
        USER_ID,
    )

    assert result["success"] is True
    assert isinstance(result["columns"], list)
    assert isinstance(result["rows"], list)
    assert result["row_count"] == 2
    assert result["truncated"] is False
    assert fake_result.closed is True


# --------------------------------------------------
# 2. Empty query result
# --------------------------------------------------

def test_empty_query_result(monkeypatch, mock_dataset):
    fake_result = setup_fake_database(
        monkeypatch,
        rows=[],
    )

    validated_query = {
        "valid": True,
        "sql": (
            f"SELECT * FROM {ALLOWED_TABLE} "
            "WHERE Employee_ID = -999"
        ),
        "table_name": ALLOWED_TABLE,
    }

    result = query_executor.execute_query(
        validated_query,
        DATASET_ID,
        USER_ID,
    )

    assert result["success"] is True
    assert result["rows"] == []
    assert result["row_count"] == 0
    assert result["truncated"] is False
    assert fake_result.closed is True


# --------------------------------------------------
# 3. Reject unvalidated query
# --------------------------------------------------

def test_reject_unvalidated_query(mock_dataset):
    validated_query = {
        "valid": False,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}",
        "table_name": ALLOWED_TABLE,
    }

    with pytest.raises(ValueError):
        query_executor.execute_query(
            validated_query,
            DATASET_ID,
            USER_ID,
        )


# --------------------------------------------------
# 4. Reject missing SQL
# --------------------------------------------------

def test_reject_missing_sql(mock_dataset):
    validated_query = {
        "valid": True,
        "table_name": ALLOWED_TABLE,
    }

    with pytest.raises(ValueError):
        query_executor.execute_query(
            validated_query,
            DATASET_ID,
            USER_ID,
        )


# --------------------------------------------------
# 5. Reject missing table name
# --------------------------------------------------

def test_reject_missing_table_name(mock_dataset):
    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}",
    }

    with pytest.raises(ValueError):
        query_executor.execute_query(
            validated_query,
            DATASET_ID,
            USER_ID,
        )


# --------------------------------------------------
# 6. Reject invalid input
# --------------------------------------------------

def test_reject_invalid_input():
    with pytest.raises(ValueError):
        query_executor.execute_query(
            "SELECT * FROM users",
            DATASET_ID,
            USER_ID,
        )


# --------------------------------------------------
# 7. Reject invalid dataset ID
# --------------------------------------------------

@pytest.mark.parametrize(
    "dataset_id",
    [0, -1, None, True, "1"],
)
def test_reject_invalid_dataset_id(dataset_id, mock_dataset):
    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}",
        "table_name": ALLOWED_TABLE,
    }

    with pytest.raises(ValueError):
        query_executor.execute_query(
            validated_query,
            dataset_id,
            USER_ID,
        )


# --------------------------------------------------
# 8. Reject invalid user ID
# --------------------------------------------------

@pytest.mark.parametrize(
    "user_id",
    [0, -1, None, True, "1"],
)
def test_reject_invalid_user_id(user_id, mock_dataset):
    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}",
        "table_name": ALLOWED_TABLE,
    }

    with pytest.raises(ValueError):
        query_executor.execute_query(
            validated_query,
            DATASET_ID,
            user_id,
        )


# --------------------------------------------------
# 9. Reject unauthorized dataset
# --------------------------------------------------

def test_reject_unauthorized_dataset(monkeypatch):
    monkeypatch.setattr(
        query_executor,
        "get_dataset_by_id",
        lambda dataset_id, user_id: None,
    )

    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}",
        "table_name": ALLOWED_TABLE,
    }

    with pytest.raises(ValueError):
        query_executor.execute_query(
            validated_query,
            DATASET_ID,
            USER_ID,
        )


# --------------------------------------------------
# 10. Reject unauthorized table
# --------------------------------------------------

def test_reject_unauthorized_table(mock_dataset):
    validated_query = {
        "valid": True,
        "sql": "SELECT * FROM users",
        "table_name": "users",
    }

    with pytest.raises(ValueError):
        query_executor.execute_query(
            validated_query,
            DATASET_ID,
            USER_ID,
        )


# --------------------------------------------------
# 11. Reject unauthorized column
# --------------------------------------------------

def test_reject_unauthorized_column(mock_dataset):
    validated_query = {
        "valid": True,
        "sql": f"SELECT Password FROM {ALLOWED_TABLE}",
        "table_name": ALLOWED_TABLE,
    }

    with pytest.raises(ValueError):
        query_executor.execute_query(
            validated_query,
            DATASET_ID,
            USER_ID,
        )


# --------------------------------------------------
# 12. Reject database execution errors
# --------------------------------------------------

def test_database_execution_error(monkeypatch, mock_dataset):
    setup_fake_database(
        monkeypatch,
        error=SQLAlchemyError(
            "Simulated database error"
        ),
    )

    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}",
        "table_name": ALLOWED_TABLE,
    }

    with pytest.raises(RuntimeError):
        query_executor.execute_query(
            validated_query,
            DATASET_ID,
            USER_ID,
        )


# --------------------------------------------------
# 13. Maximum row limit
# --------------------------------------------------

def test_maximum_row_limit(monkeypatch, mock_dataset):
    rows = [
        FakeRow({
            "Employee_ID": index,
            "Employee_Name": f"Employee {index}",
        })
        for index in range(501)
    ]

    fake_result = setup_fake_database(
        monkeypatch,
        rows=rows,
    )

    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}",
        "table_name": ALLOWED_TABLE,
    }

    result = query_executor.execute_query(
        validated_query,
        DATASET_ID,
        USER_ID,
    )

    assert result["success"] is True
    assert result["row_count"] == 500
    assert len(result["rows"]) == 500
    assert result["truncated"] is True
    assert fake_result.closed is True


# --------------------------------------------------
# 14. Reject empty column metadata
# --------------------------------------------------

def test_reject_empty_column_metadata(monkeypatch, mock_dataset):
    monkeypatch.setattr(
        query_executor,
        "get_dataset_columns",
        lambda dataset_id, user_id: [],
    )

    validated_query = {
        "valid": True,
        "sql": f"SELECT * FROM {ALLOWED_TABLE}",
        "table_name": ALLOWED_TABLE,
    }

    with pytest.raises(ValueError):
        query_executor.execute_query(
            validated_query,
            DATASET_ID,
            USER_ID,
        )
