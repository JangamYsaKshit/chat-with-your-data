
import json
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import SQLAlchemyError

import backend.chatbot.conversation_manager as cm


# =========================================================
# TEST DATA
# =========================================================

USER_ID = 1
DATASET_ID = 5
CONVERSATION_ID = 101

SAMPLE_TITLE = "Revenue Analysis"
SAMPLE_CONTENT = "Show total revenue."


# =========================================================
# FIXTURES
# =========================================================

@pytest.fixture
def mock_database(monkeypatch):
    """
    Mock SQLAlchemy engine and database connection.

    No real MySQL connection is used in these tests.
    """

    engine = MagicMock()
    connection = MagicMock()

    begin_context = MagicMock()
    begin_context.__enter__.return_value = connection
    begin_context.__exit__.return_value = False

    connect_context = MagicMock()
    connect_context.__enter__.return_value = connection
    connect_context.__exit__.return_value = False

    engine.begin.return_value = begin_context
    engine.connect.return_value = connect_context

    monkeypatch.setattr(cm, "engine", engine)

    return {
        "engine": engine,
        "connection": connection
    }


def make_result(
    lastrowid=None,
    rowcount=1,
    fetchone_value=(1,),
    rows=None
):
    """Create a mock SQLAlchemy execution result."""

    result = MagicMock()
    result.lastrowid = lastrowid
    result.rowcount = rowcount
    result.fetchone.return_value = fetchone_value

    result.mappings.return_value.all.return_value = (
        rows if rows is not None else []
    )

    return result


# =========================================================
# 1. ID VALIDATION
# =========================================================

@pytest.mark.parametrize(
    "value",
    [
        0,
        -1,
        -100,
        None,
        "1",
        "abc",
        1.5,
        True,
        False,
        [],
        {},
    ]
)
def test_validate_id_rejects_invalid_values(value):

    with pytest.raises(ValueError):
        cm._validate_id(value, "user ID")


@pytest.mark.parametrize("value", [1, 5, 100, 999999])
def test_validate_id_accepts_positive_integers(value):

    assert cm._validate_id(value, "user ID") is None


# =========================================================
# 2. JSON SERIALIZATION
# =========================================================

def test_json_safe_decimal():

    result = cm._json_safe(Decimal("15000.50"))

    assert result == 15000.50
    assert isinstance(result, float)


def test_json_safe_datetime():

    value = datetime(2026, 12, 29, 10, 30, 0)

    result = cm._json_safe(value)

    assert result == "2026-12-29T10:30:00"


def test_json_safe_date():

    value = date(2026, 12, 29)

    result = cm._json_safe(value)

    assert result == "2026-12-29"


def test_json_safe_nested_dictionary():

    value = {
        "revenue": Decimal("15000.50"),
        "details": {
            "date": date(2026, 12, 29),
            "values": [Decimal("10.5"), Decimal("20.5")]
        }
    }

    result = cm._json_safe(value)

    assert result == {
        "revenue": 15000.50,
        "details": {
            "date": "2026-12-29",
            "values": [10.5, 20.5]
        }
    }


def test_json_safe_tuple():

    result = cm._json_safe((1, 2, 3))

    assert result == [1, 2, 3]


def test_json_safe_non_finite_float():

    assert cm._json_safe(float("nan")) is None
    assert cm._json_safe(float("inf")) is None
    assert cm._json_safe(float("-inf")) is None


def test_json_safe_supported_primitive_values():

    values = [
        None,
        "hello",
        100,
        10.5,
        True,
        False
    ]

    for value in values:
        assert cm._json_safe(value) == value


def test_json_safe_unsupported_object():

    with pytest.raises(ValueError, match="Unsupported value"):
        cm._json_safe(object())


# =========================================================
# 3. CREATE CONVERSATION
# =========================================================

def test_create_conversation_success(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = [
        make_result(fetchone_value=(DATASET_ID,)),
        make_result(lastrowid=CONVERSATION_ID)
    ]

    result = cm.create_conversation(
        USER_ID,
        DATASET_ID,
        SAMPLE_TITLE
    )

    assert result == CONVERSATION_ID
    assert connection.execute.call_count == 2


def test_create_conversation_default_title(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = [
        make_result(fetchone_value=(DATASET_ID,)),
        make_result(lastrowid=CONVERSATION_ID)
    ]

    result = cm.create_conversation(USER_ID, DATASET_ID)

    assert result == CONVERSATION_ID

    insert_parameters = connection.execute.call_args_list[1].args[1]

    assert insert_parameters["title"] == "New Conversation"


def test_create_conversation_strips_title(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = [
        make_result(fetchone_value=(DATASET_ID,)),
        make_result(lastrowid=CONVERSATION_ID)
    ]

    cm.create_conversation(
        USER_ID,
        DATASET_ID,
        "  Revenue Analysis  "
    )

    insert_parameters = connection.execute.call_args_list[1].args[1]

    assert insert_parameters["title"] == "Revenue Analysis"


@pytest.mark.parametrize(
    "user_id,dataset_id",
    [
        (0, DATASET_ID),
        (-1, DATASET_ID),
        (USER_ID, 0),
        (USER_ID, -1),
        (True, DATASET_ID),
        (USER_ID, False)
    ]
)
def test_create_conversation_rejects_invalid_ids(
    mock_database,
    user_id,
    dataset_id
):

    with pytest.raises(ValueError):
        cm.create_conversation(user_id, dataset_id)

    mock_database["connection"].execute.assert_not_called()


@pytest.mark.parametrize(
    "title",
    [
        "",
        " ",
        "\n",
        "\t"
    ]
)
def test_create_conversation_rejects_empty_title(
    mock_database,
    title
):

    with pytest.raises(ValueError, match="cannot be empty"):
        cm.create_conversation(USER_ID, DATASET_ID, title)


def test_create_conversation_rejects_non_string_title(mock_database):

    with pytest.raises(ValueError):
        cm.create_conversation(USER_ID, DATASET_ID, 123)


def test_create_conversation_rejects_title_over_255_characters(
    mock_database
):

    with pytest.raises(ValueError, match="255"):
        cm.create_conversation(
            USER_ID,
            DATASET_ID,
            "A" * 256
        )


def test_create_conversation_rejects_unauthorized_dataset(
    mock_database
):

    connection = mock_database["connection"]

    connection.execute.return_value = make_result(
        fetchone_value=None
    )

    with pytest.raises(ValueError, match="Dataset not found"):

        cm.create_conversation(USER_ID, DATASET_ID)

    assert connection.execute.call_count == 1


def test_create_conversation_database_error(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = SQLAlchemyError("Database failure")

    with pytest.raises(RuntimeError, match="database operation failed"):

        cm.create_conversation(USER_ID, DATASET_ID)


# =========================================================
# 4. ADD MESSAGE
# =========================================================

def test_add_message_success(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = [
        make_result(fetchone_value=(CONVERSATION_ID,)),
        make_result(lastrowid=201),
        make_result()
    ]

    result = cm.add_message(
        CONVERSATION_ID,
        USER_ID,
        DATASET_ID,
        "user",
        SAMPLE_CONTENT
    )

    assert result == 201
    assert connection.execute.call_count == 3


def test_add_message_strips_content(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = [
        make_result(fetchone_value=(CONVERSATION_ID,)),
        make_result(lastrowid=201),
        make_result()
    ]

    cm.add_message(
        CONVERSATION_ID,
        USER_ID,
        DATASET_ID,
        "user",
        "  Show total revenue.  "
    )

    insert_parameters = connection.execute.call_args_list[1].args[1]

    assert insert_parameters["message_content"] == "Show total revenue."


def test_add_message_saves_sql(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = [
        make_result(fetchone_value=(CONVERSATION_ID,)),
        make_result(lastrowid=201),
        make_result()
    ]

    sql = "SELECT SUM(revenue) FROM dataset_test"

    cm.add_message(
        CONVERSATION_ID,
        USER_ID,
        DATASET_ID,
        "assistant",
        "Total revenue",
        generated_sql=sql
    )

    parameters = connection.execute.call_args_list[1].args[1]

    assert parameters["generated_sql"] == sql


def test_add_message_serializes_query_results(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = [
        make_result(fetchone_value=(CONVERSATION_ID,)),
        make_result(lastrowid=201),
        make_result()
    ]

    results = {
        "columns": ["revenue"],
        "rows": [
            {"revenue": Decimal("15000.50")}
        ]
    }

    cm.add_message(
        CONVERSATION_ID,
        USER_ID,
        DATASET_ID,
        "assistant",
        "Total revenue",
        query_results=results
    )

    parameters = connection.execute.call_args_list[1].args[1]

    stored_results = json.loads(parameters["query_results"])

    assert stored_results["rows"][0]["revenue"] == 15000.50


def test_add_message_serializes_visualization_metadata(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = [
        make_result(fetchone_value=(CONVERSATION_ID,)),
        make_result(lastrowid=201),
        make_result()
    ]

    metadata = {
        "chart_type": "bar",
        "x_column": "department",
        "y_column": "revenue"
    }

    cm.add_message(
        CONVERSATION_ID,
        USER_ID,
        DATASET_ID,
        "assistant",
        "Revenue chart",
        visualization_metadata=metadata
    )

    parameters = connection.execute.call_args_list[1].args[1]

    stored_metadata = json.loads(
        parameters["visualization_metadata"]
    )

    assert stored_metadata == metadata


@pytest.mark.parametrize(
    "role",
    [
        "system",
        "admin",
        "invalid",
        "",
        None
    ]
)
def test_add_message_rejects_invalid_role(mock_database, role):

    with pytest.raises(ValueError, match="Invalid message role"):

        cm.add_message(
            CONVERSATION_ID,
            USER_ID,
            DATASET_ID,
            role,
            SAMPLE_CONTENT
        )


@pytest.mark.parametrize(
    "content",
    [
        "",
        " ",
        None,
        123
    ]
)
def test_add_message_rejects_invalid_content(mock_database, content):

    with pytest.raises(ValueError, match="content cannot be empty"):

        cm.add_message(
            CONVERSATION_ID,
            USER_ID,
            DATASET_ID,
            "user",
            content
        )


def test_add_message_rejects_invalid_generated_sql(mock_database):

    with pytest.raises(ValueError, match="Generated SQL"):

        cm.add_message(
            CONVERSATION_ID,
            USER_ID,
            DATASET_ID,
            "assistant",
            "Answer",
            generated_sql=123
        )


def test_add_message_rejects_non_dictionary_query_results(mock_database):

    with pytest.raises(ValueError, match="Query results"):

        cm.add_message(
            CONVERSATION_ID,
            USER_ID,
            DATASET_ID,
            "assistant",
            "Answer",
            query_results=["invalid"]
        )


def test_add_message_rejects_non_dictionary_visualization(mock_database):

    with pytest.raises(ValueError, match="Visualization metadata"):

        cm.add_message(
            CONVERSATION_ID,
            USER_ID,
            DATASET_ID,
            "assistant",
            "Answer",
            visualization_metadata=["invalid"]
        )


def test_add_message_rejects_unauthorized_conversation(mock_database):

    connection = mock_database["connection"]

    connection.execute.return_value = make_result(
        fetchone_value=None
    )

    with pytest.raises(ValueError, match="Conversation not found"):

        cm.add_message(
            CONVERSATION_ID,
            USER_ID,
            DATASET_ID,
            "user",
            SAMPLE_CONTENT
        )

    assert connection.execute.call_count == 1


def test_add_message_database_error(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = SQLAlchemyError("Database failure")

    with pytest.raises(RuntimeError, match="database operation failed"):

        cm.add_message(
            CONVERSATION_ID,
            USER_ID,
            DATASET_ID,
            "user",
            SAMPLE_CONTENT
        )


# =========================================================
# 5. GET CONVERSATION HISTORY
# =========================================================

def test_get_conversation_history_success(mock_database):

    connection = mock_database["connection"]

    sample_messages = [
        {
            "message_id": 1,
            "role": "user",
            "content": "Show total revenue.",
            "generated_sql": None,
            "query_results": None,
            "visualization_metadata": None,
            "timestamp": datetime(2026, 12, 29, 10, 0)
        },
        {
            "message_id": 2,
            "role": "assistant",
            "content": "Total revenue is €15,000.",
            "generated_sql": "SELECT SUM(revenue)",
            "query_results": None,
            "visualization_metadata": None,
            "timestamp": datetime(2026, 12, 29, 10, 1)
        }
    ]

    connection.execute.side_effect = [
        make_result(fetchone_value=(CONVERSATION_ID,)),
        make_result(rows=sample_messages)
    ]

    result = cm.get_conversation_history(
        CONVERSATION_ID,
        USER_ID,
        DATASET_ID
    )

    assert len(result) == 2
    assert result[0]["role"] == "user"
    assert result[1]["role"] == "assistant"
    assert result[0]["content"] == "Show total revenue."


def test_get_conversation_history_restores_query_results(mock_database):

    connection = mock_database["connection"]

    sample_messages = [
        {
            "message_id": 1,
            "role": "assistant",
            "content": "Revenue results",
            "generated_sql": "SELECT revenue",
            "query_results": '{"columns": ["revenue"], "rows": []}',
            "visualization_metadata": None,
            "timestamp": datetime(2026, 12, 29)
        }
    ]

    connection.execute.side_effect = [
        make_result(fetchone_value=(CONVERSATION_ID,)),
        make_result(rows=sample_messages)
    ]

    result = cm.get_conversation_history(
        CONVERSATION_ID,
        USER_ID,
        DATASET_ID
    )

    assert result[0]["query_results"] == {
        "columns": ["revenue"],
        "rows": []
    }


def test_get_conversation_history_restores_visualization_metadata(
    mock_database
):

    connection = mock_database["connection"]

    sample_messages = [
        {
            "message_id": 1,
            "role": "assistant",
            "content": "Revenue chart",
            "generated_sql": None,
            "query_results": None,
            "visualization_metadata": '{"chart_type": "bar"}',
            "timestamp": datetime(2026, 12, 29)
        }
    ]

    connection.execute.side_effect = [
        make_result(fetchone_value=(CONVERSATION_ID,)),
        make_result(rows=sample_messages)
    ]

    result = cm.get_conversation_history(
        CONVERSATION_ID,
        USER_ID,
        DATASET_ID
    )

    assert result[0]["visualization_metadata"] == {
        "chart_type": "bar"
    }


def test_get_conversation_history_handles_invalid_json(mock_database):

    connection = mock_database["connection"]

    sample_messages = [
        {
            "message_id": 1,
            "role": "assistant",
            "content": "Answer",
            "generated_sql": None,
            "query_results": "{invalid json",
            "visualization_metadata": "{invalid json",
            "timestamp": datetime(2026, 12, 29)
        }
    ]

    connection.execute.side_effect = [
        make_result(fetchone_value=(CONVERSATION_ID,)),
        make_result(rows=sample_messages)
    ]

    result = cm.get_conversation_history(
        CONVERSATION_ID,
        USER_ID,
        DATASET_ID
    )

    assert result[0]["query_results"] is None
    assert result[0]["visualization_metadata"] is None


def test_get_conversation_history_rejects_unauthorized_conversation(
    mock_database
):

    connection = mock_database["connection"]

    connection.execute.return_value = make_result(
        fetchone_value=None
    )

    with pytest.raises(ValueError, match="Conversation not found"):

        cm.get_conversation_history(
            CONVERSATION_ID,
            USER_ID,
            DATASET_ID
        )

    assert connection.execute.call_count == 1


def test_get_conversation_history_database_error(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = SQLAlchemyError("Database failure")

    with pytest.raises(RuntimeError, match="database operation failed"):

        cm.get_conversation_history(
            CONVERSATION_ID,
            USER_ID,
            DATASET_ID
        )


# =========================================================
# 6. GET USER CONVERSATIONS
# =========================================================

def test_get_user_conversations_success(mock_database):

    connection = mock_database["connection"]

    sample_conversations = [
        {
            "conversation_id": 101,
            "title": "Revenue Analysis",
            "created_at": datetime(2026, 12, 29),
            "updated_at": datetime(2026, 12, 29)
        },
        {
            "conversation_id": 102,
            "title": "Sales Analysis",
            "created_at": datetime(2026, 12, 28),
            "updated_at": datetime(2026, 12, 28)
        }
    ]

    connection.execute.return_value = make_result(
        rows=sample_conversations
    )

    result = cm.get_user_conversations(USER_ID, DATASET_ID)

    assert len(result) == 2
    assert result[0]["title"] == "Revenue Analysis"
    assert result[1]["title"] == "Sales Analysis"


def test_get_user_conversations_returns_empty_list(mock_database):

    connection = mock_database["connection"]

    connection.execute.return_value = make_result(rows=[])

    result = cm.get_user_conversations(USER_ID, DATASET_ID)

    assert result == []


def test_get_user_conversations_database_error(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = SQLAlchemyError("Database failure")

    with pytest.raises(RuntimeError, match="database operation failed"):

        cm.get_user_conversations(USER_ID, DATASET_ID)


# =========================================================
# 7. RENAME CONVERSATION
# =========================================================

def test_rename_conversation_success(mock_database):

    connection = mock_database["connection"]

    connection.execute.return_value = make_result(rowcount=1)

    result = cm.rename_conversation(
        CONVERSATION_ID,
        USER_ID,
        "Updated Revenue Analysis"
    )

    assert result == {
        "success": True,
        "message": "Conversation renamed successfully."
    }


def test_rename_conversation_strips_title(mock_database):

    connection = mock_database["connection"]

    connection.execute.return_value = make_result(rowcount=1)

    cm.rename_conversation(
        CONVERSATION_ID,
        USER_ID,
        "  Updated Title  "
    )

    parameters = connection.execute.call_args.args[1]

    assert parameters["title"] == "Updated Title"


@pytest.mark.parametrize(
    "title",
    [
        "",
        " ",
        "\n",
        "\t"
    ]
)
def test_rename_conversation_rejects_empty_title(
    mock_database,
    title
):

    with pytest.raises(ValueError, match="cannot be empty"):

        cm.rename_conversation(
            CONVERSATION_ID,
            USER_ID,
            title
        )


def test_rename_conversation_rejects_non_string_title(mock_database):

    with pytest.raises(ValueError, match="must be text"):

        cm.rename_conversation(
            CONVERSATION_ID,
            USER_ID,
            123
        )


def test_rename_conversation_rejects_title_over_255_characters(
    mock_database
):

    with pytest.raises(ValueError, match="255"):

        cm.rename_conversation(
            CONVERSATION_ID,
            USER_ID,
            "A" * 256
        )


def test_rename_conversation_rejects_unauthorized_user(mock_database):

    connection = mock_database["connection"]

    connection.execute.return_value = make_result(rowcount=0)

    with pytest.raises(ValueError, match="Conversation not found"):

        cm.rename_conversation(
            CONVERSATION_ID,
            USER_ID,
            "New Title"
        )


def test_rename_conversation_database_error(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = SQLAlchemyError("Database failure")

    with pytest.raises(RuntimeError, match="database operation failed"):

        cm.rename_conversation(
            CONVERSATION_ID,
            USER_ID,
            "New Title"
        )


# =========================================================
# 8. CLEAR CONVERSATION
# =========================================================

def test_clear_conversation_success(mock_database):

    connection = mock_database["connection"]

    connection.execute.return_value = make_result(rowcount=1)

    result = cm.clear_conversation(
        CONVERSATION_ID,
        USER_ID
    )

    assert result == {
        "success": True,
        "message": "Conversation deleted successfully."
    }


def test_clear_conversation_rejects_unauthorized_user(mock_database):

    connection = mock_database["connection"]

    connection.execute.return_value = make_result(rowcount=0)

    with pytest.raises(ValueError, match="Conversation not found"):

        cm.clear_conversation(
            CONVERSATION_ID,
            USER_ID
        )


def test_clear_conversation_rejects_invalid_conversation_id(
    mock_database
):

    with pytest.raises(ValueError):

        cm.clear_conversation(0, USER_ID)

    mock_database["connection"].execute.assert_not_called()


def test_clear_conversation_rejects_invalid_user_id(mock_database):

    with pytest.raises(ValueError):

        cm.clear_conversation(CONVERSATION_ID, 0)

    mock_database["connection"].execute.assert_not_called()


def test_clear_conversation_database_error(mock_database):

    connection = mock_database["connection"]

    connection.execute.side_effect = SQLAlchemyError("Database failure")

    with pytest.raises(RuntimeError, match="database operation failed"):

        cm.clear_conversation(
            CONVERSATION_ID,
            USER_ID
        )
