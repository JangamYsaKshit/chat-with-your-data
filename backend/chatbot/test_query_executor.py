
import pytest

from sqlalchemy.exc import SQLAlchemyError

from backend.chatbot import query_executor


# --------------------------------------------------
# Test configuration
# --------------------------------------------------

DATASET_ID = 16
USER_ID = 2

TABLE_NAME = "dataset_8d67d5f3aa4141358f021e01720a844f"

ALLOWED_COLUMNS = [
    "Customer_ID",
    "Country",
    "Monthly_Spend_EUR"
]

VALIDATED_QUERY = {
    "valid": True,
    "sql": (
        f"SELECT Country, COUNT(*) AS customer_count "
        f"FROM {TABLE_NAME} "
        f"GROUP BY Country"
    ),
    "table_name": TABLE_NAME
}

DATASET = {
    "dataset_id": DATASET_ID,
    "user_id": USER_ID,
    "table_name": TABLE_NAME
}

DATASET_COLUMNS = [
    {"column_name": column}
    for column in ALLOWED_COLUMNS
]


# --------------------------------------------------
# Fake database objects
# --------------------------------------------------

class FakeRow:
    def __init__(self, data):
        self._mapping = data


class FakeResult:
    def __init__(self, rows=None, columns=None):
        self.rows = rows or []
        self.columns = columns or []
        self.closed = False
        self.fetchmany_limit = None

    def keys(self):
        return self.columns

    def fetchmany(self, limit):
        self.fetchmany_limit = limit
        return self.rows[:limit]

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, result=None, error=None):
        self.result = result or FakeResult()
        self.error = error
        self.executed_sql = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, sql):
        self.executed_sql = str(sql)

        if self.error is not None:
            raise self.error

        return self.result


class FakeEngine:
    def __init__(self, connection):
        self.connection = connection

    def connect(self):
        return self.connection


# --------------------------------------------------
# Test helpers
# --------------------------------------------------

def setup_fake_database(
    monkeypatch,
    rows=None,
    columns=None,
    database_error=None
):
    fake_result = FakeResult(
        rows=rows,
        columns=columns or ["Country", "customer_count"]
    )

    fake_connection = FakeConnection(
        result=fake_result,
        error=database_error
    )

    fake_engine = FakeEngine(fake_connection)

    monkeypatch.setattr(
        query_executor,
        "engine",
        fake_engine
    )

    monkeypatch.setattr(
        query_executor,
        "get_dataset_by_id",
        lambda **kwargs: DATASET
    )

    monkeypatch.setattr(
        query_executor,
        "get_dataset_columns",
        lambda **kwargs: DATASET_COLUMNS
    )

    validation_calls = []

    def fake_validate_sql(**kwargs):
        validation_calls.append(kwargs)

        return {
            "valid": True,
            "sql": kwargs["sql_query"],
            "table_name": kwargs["allowed_table"]
        }

    monkeypatch.setattr(
        query_executor,
        "validate_sql",
        fake_validate_sql
    )

    return (
        fake_connection,
        fake_result,
        validation_calls
    )


def execute_valid_query():
    return query_executor.execute_query(
        validated_query=VALIDATED_QUERY.copy(),
        dataset_id=DATASET_ID,
        user_id=USER_ID
    )


# --------------------------------------------------
# 1. Successful query execution
# --------------------------------------------------

def test_successful_query_execution(monkeypatch):
    rows = [
        FakeRow({
            "Country": "Germany",
            "customer_count": 15
        }),
        FakeRow({
            "Country": "India",
            "customer_count": 20
        })
    ]

    connection, result, validation_calls = setup_fake_database(
        monkeypatch,
        rows=rows
    )

    response = execute_valid_query()

    assert response["success"] is True
    assert response["columns"] == [
        "Country",
        "customer_count"
    ]
    assert response["row_count"] == 2
    assert response["truncated"] is False
    assert response["max_rows"] == 500
    assert response["table_name"] == TABLE_NAME

    assert response["rows"] == [
        {
            "Country": "Germany",
            "customer_count": 15
        },
        {
            "Country": "India",
            "customer_count": 20
        }
    ]

    assert len(validation_calls) == 1
    assert result.closed is True


def test_empty_query_results(monkeypatch):
    _, result, _ = setup_fake_database(
        monkeypatch,
        rows=[],
        columns=["Country", "customer_count"]
    )

    response = execute_valid_query()

    assert response["success"] is True
    assert response["rows"] == []
    assert response["row_count"] == 0
    assert response["truncated"] is False
    assert result.closed is True


# --------------------------------------------------
# 2. Validated query input checks
# --------------------------------------------------

@pytest.mark.parametrize(
    "validated_query",
    [
        None,
        [],
        "SELECT * FROM dataset",
        123
    ]
)
def test_reject_invalid_query_structure(validated_query):
    with pytest.raises(ValueError):
        query_executor.execute_query(
            validated_query,
            DATASET_ID,
            USER_ID
        )


def test_reject_unvalidated_query():
    query = VALIDATED_QUERY.copy()
    query["valid"] = False

    with pytest.raises(ValueError):
        query_executor.execute_query(
            query,
            DATASET_ID,
            USER_ID
        )


@pytest.mark.parametrize(
    "sql_query",
    [
        None,
        "",
        "   ",
        123
    ]
)
def test_reject_invalid_sql(sql_query):
    query = VALIDATED_QUERY.copy()
    query["sql"] = sql_query

    with pytest.raises(ValueError):
        query_executor.execute_query(
            query,
            DATASET_ID,
            USER_ID
        )


# --------------------------------------------------
# 3. Dataset and user ID validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "dataset_id",
    [0, -1, None, True, "16", 1.5]
)
def test_reject_invalid_dataset_id(dataset_id):
    with pytest.raises(ValueError):
        query_executor.execute_query(
            VALIDATED_QUERY,
            dataset_id,
            USER_ID
        )


@pytest.mark.parametrize(
    "user_id",
    [0, -1, None, True, "2", 1.5]
)
def test_reject_invalid_user_id(user_id):
    with pytest.raises(ValueError):
        query_executor.execute_query(
            VALIDATED_QUERY,
            DATASET_ID,
            user_id
        )


# --------------------------------------------------
# 4. Dataset ownership verification
# --------------------------------------------------

def test_reject_unauthorized_dataset(monkeypatch):
    monkeypatch.setattr(
        query_executor,
        "get_dataset_by_id",
        lambda **kwargs: None
    )

    with pytest.raises(ValueError):
        execute_valid_query()


def test_dataset_ownership_uses_correct_ids(monkeypatch):
    captured = {}

    # First install all default mocks.
    setup_fake_database(monkeypatch)

    # Then replace the dataset lookup mock.
    def fake_get_dataset(**kwargs):
        captured.update(kwargs)
        return DATASET

    monkeypatch.setattr(
        query_executor,
        "get_dataset_by_id",
        fake_get_dataset
    )

    execute_valid_query()

    assert captured == {
        "dataset_id": DATASET_ID,
        "user_id": USER_ID
    }


# --------------------------------------------------
# 5. Table validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "table_name",
    [
        None,
        "",
        "customers",
        "dataset_123",
        "dataset_" + "G" * 32,
        "dataset_" + "a" * 31
    ]
)
def test_reject_invalid_dataset_table_name(
    monkeypatch,
    table_name
):
    monkeypatch.setattr(
        query_executor,
        "get_dataset_by_id",
        lambda **kwargs: {
            **DATASET,
            "table_name": table_name
        }
    )

    with pytest.raises(ValueError):
        execute_valid_query()


def test_reject_unauthorized_table(monkeypatch):
    setup_fake_database(monkeypatch)

    query = VALIDATED_QUERY.copy()
    query["table_name"] = "dataset_" + "a" * 32

    with pytest.raises(ValueError):
        query_executor.execute_query(
            query,
            DATASET_ID,
            USER_ID
        )


# --------------------------------------------------
# 6. Column metadata validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "dataset_columns",
    [
        None,
        [],
        "invalid",
        [{}],
        [{"column_name": None}],
        [{"column_name": ""}],
        [{"column_name": 123}]
    ]
)
def test_reject_invalid_column_metadata(
    monkeypatch,
    dataset_columns
):
    setup_fake_database(monkeypatch)

    monkeypatch.setattr(
        query_executor,
        "get_dataset_columns",
        lambda **kwargs: dataset_columns
    )

    with pytest.raises(ValueError):
        execute_valid_query()


def test_column_metadata_uses_correct_ids(monkeypatch):
    captured = {}

    setup_fake_database(monkeypatch)

    def fake_get_columns(**kwargs):
        captured.update(kwargs)
        return DATASET_COLUMNS

    monkeypatch.setattr(
        query_executor,
        "get_dataset_columns",
        fake_get_columns
    )

    execute_valid_query()

    assert captured == {
        "dataset_id": DATASET_ID,
        "user_id": USER_ID
    }


# --------------------------------------------------
# 7. SQL revalidation
# --------------------------------------------------

def test_sql_is_revalidated_with_trusted_metadata(monkeypatch):
    _, _, validation_calls = setup_fake_database(
        monkeypatch
    )

    execute_valid_query()

    assert len(validation_calls) == 1

    assert validation_calls[0]["sql_query"] == (
        VALIDATED_QUERY["sql"]
    )

    assert validation_calls[0]["allowed_table"] == TABLE_NAME

    assert validation_calls[0]["allowed_columns"] == (
        ALLOWED_COLUMNS
    )


def test_reject_sql_when_revalidation_fails(monkeypatch):
    setup_fake_database(monkeypatch)

    def fake_validate_sql(**kwargs):
        raise ValueError("SQL validation failed.")

    monkeypatch.setattr(
        query_executor,
        "validate_sql",
        fake_validate_sql
    )

    with pytest.raises(ValueError):
        execute_valid_query()


# --------------------------------------------------
# 8. MySQL execution-time limit
# --------------------------------------------------

def test_execution_time_hint_is_added(monkeypatch):
    connection, _, _ = setup_fake_database(
        monkeypatch
    )

    execute_valid_query()

    assert (
        "MAX_EXECUTION_TIME(10000)"
        in connection.executed_sql
    )

    assert connection.executed_sql.lstrip().startswith(
        "SELECT"
    )


# --------------------------------------------------
# 9. Maximum result limit
# --------------------------------------------------

def test_query_result_is_limited_to_500_rows(monkeypatch):
    rows = [
        FakeRow({
            "Customer_ID": index
        })
        for index in range(501)
    ]

    _, result, _ = setup_fake_database(
        monkeypatch,
        rows=rows,
        columns=["Customer_ID"]
    )

    response = execute_valid_query()

    assert result.fetchmany_limit == 501
    assert response["row_count"] == 500
    assert len(response["rows"]) == 500
    assert response["truncated"] is True
    assert response["rows"][0]["Customer_ID"] == 0
    assert response["rows"][-1]["Customer_ID"] == 499
    assert result.closed is True


def test_query_result_under_limit_is_not_truncated(monkeypatch):
    rows = [
        FakeRow({"Customer_ID": index})
        for index in range(10)
    ]

    setup_fake_database(
        monkeypatch,
        rows=rows,
        columns=["Customer_ID"]
    )

    response = execute_valid_query()

    assert response["row_count"] == 10
    assert response["truncated"] is False


# --------------------------------------------------
# 10. Database error handling
# --------------------------------------------------

def test_database_execution_error(monkeypatch):
    setup_fake_database(
        monkeypatch,
        database_error=SQLAlchemyError(
            "Simulated database error"
        )
    )

    with pytest.raises(
        RuntimeError,
        match="Database query execution failed"
    ):
        execute_valid_query()
