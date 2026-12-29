
import copy
import json

import pytest

from backend.chatbot.prompt_builder import (
    validate_user_question,
    validate_schema,
    validate_conversation_history,
    prepare_schema_information,
    get_system_prompt,
    build_sql_prompt,
)


# ---------------------------------------------------------
# Test dataset schema
# ---------------------------------------------------------

DATASET_SCHEMA = {
    "dataset_name": "test_sales_dataset",
    "table_name": "dataset_a80679576dd147b9a33cd91bfa0df558",
    "total_rows": 51,
    "total_columns": 4,
    "columns": [
        {
            "column_name": "order_id",
            "data_type": "int",
            "inferred_data_type": "integer",
            "missing_values": 0,
            "unique_values": 51,
            "missing_percentage": 0.0,
            "numerical_statistics": {
                "min": 1,
                "max": 51,
                "mean": 26
            }
        },
        {
            "column_name": "revenue",
            "data_type": "float",
            "inferred_data_type": "numeric",
            "missing_values": 0,
            "unique_values": 45,
            "missing_percentage": 0.0,
            "numerical_statistics": {
                "min": 10.5,
                "max": 500.0,
                "mean": 150.25
            }
        },
        {
            "column_name": "order_date",
            "data_type": "date",
            "inferred_data_type": "date",
            "missing_values": 0,
            "unique_values": 30,
            "missing_percentage": 0.0,
            "date_information": {
                "min_date": "2026-01-01",
                "max_date": "2026-01-30"
            }
        },
        {
            "column_name": "is_active",
            "data_type": "varchar",
            "inferred_data_type": "boolean",
            "missing_values": 0,
            "unique_values": 2,
            "missing_percentage": 0.0,
            "boolean_distribution": [
                {"value": "yes", "count": 30},
                {"value": "no", "count": 21}
            ]
        }
    ],
    "profile_overview": {
        "total_rows": 51,
        "total_columns": 4
    },
    "profile_status": "completed"
}


# ---------------------------------------------------------
# Helper function
# ---------------------------------------------------------

def build_test_prompt(
    question="What is the total revenue?",
    schema=None,
    history=None
):
    """
    Build a SQL prompt using the test schema.
    """

    if schema is None:
        schema = copy.deepcopy(DATASET_SCHEMA)

    return build_sql_prompt(
        user_question=question,
        schema=schema,
        conversation_history=history
    )


# ---------------------------------------------------------
# User question validation
# ---------------------------------------------------------

def test_validate_user_question_success():
    result = validate_user_question(
        "What is the total revenue?"
    )

    assert result == "What is the total revenue?"


@pytest.mark.parametrize(
    "question",
    [
        "",
        "   ",
        None,
        123,
        [],
        {},
    ]
)
def test_validate_user_question_rejects_invalid_input(question):

    with pytest.raises(ValueError):
        validate_user_question(question)


def test_validate_user_question_strips_whitespace():

    result = validate_user_question(
        "  What is the total revenue?  "
    )

    assert result == "What is the total revenue?"


# ---------------------------------------------------------
# Schema validation
# ---------------------------------------------------------

def test_validate_schema_success():

    schema = copy.deepcopy(DATASET_SCHEMA)

    result = validate_schema(schema)

    assert result is not None


def test_reject_non_dictionary_schema():

    with pytest.raises(ValueError):
        validate_schema([])


def test_reject_missing_dataset_name():

    schema = copy.deepcopy(DATASET_SCHEMA)
    del schema["dataset_name"]

    with pytest.raises(ValueError):
        validate_schema(schema)


def test_reject_missing_table_name():

    schema = copy.deepcopy(DATASET_SCHEMA)
    del schema["table_name"]

    with pytest.raises(ValueError):
        validate_schema(schema)


def test_reject_invalid_table_name():

    schema = copy.deepcopy(DATASET_SCHEMA)
    schema["table_name"] = "users"

    with pytest.raises(ValueError):
        validate_schema(schema)


def test_reject_invalid_total_rows():

    schema = copy.deepcopy(DATASET_SCHEMA)
    schema["total_rows"] = -1

    with pytest.raises(ValueError):
        validate_schema(schema)


def test_reject_invalid_total_columns():

    schema = copy.deepcopy(DATASET_SCHEMA)
    schema["total_columns"] = -1

    with pytest.raises(ValueError):
        validate_schema(schema)


def test_reject_non_list_columns():

    schema = copy.deepcopy(DATASET_SCHEMA)
    schema["columns"] = {}

    with pytest.raises(ValueError):
        validate_schema(schema)


def test_reject_column_count_mismatch():

    schema = copy.deepcopy(DATASET_SCHEMA)
    schema["total_columns"] = 10

    with pytest.raises(ValueError):
        validate_schema(schema)


def test_reject_missing_column_name():

    schema = copy.deepcopy(DATASET_SCHEMA)
    del schema["columns"][0]["column_name"]

    with pytest.raises(ValueError):
        validate_schema(schema)


def test_reject_duplicate_column_names():

    schema = copy.deepcopy(DATASET_SCHEMA)
    schema["columns"][1]["column_name"] = "order_id"

    with pytest.raises(ValueError):
        validate_schema(schema)


def test_reject_invalid_column_structure():

    schema = copy.deepcopy(DATASET_SCHEMA)
    schema["columns"][0] = "invalid"

    with pytest.raises(ValueError):
        validate_schema(schema)


# ---------------------------------------------------------
# Numerical statistics validation
# ---------------------------------------------------------

def test_accept_valid_numerical_statistics():

    schema = copy.deepcopy(DATASET_SCHEMA)

    schema["columns"][0]["numerical_statistics"] = {
        "min": 1,
        "max": 100,
        "mean": 50
    }

    result = validate_schema(schema)

    assert result is not None


@pytest.mark.parametrize(
    "numerical_statistics",
    [
        [],
        "invalid",
        123,
        ["min", "max"],
    ]
)
def test_reject_invalid_numerical_statistics(
    numerical_statistics
):

    schema = copy.deepcopy(DATASET_SCHEMA)

    schema["columns"][0][
        "numerical_statistics"
    ] = numerical_statistics

    with pytest.raises(
        ValueError,
        match="Invalid numerical_statistics"
    ):
        validate_schema(schema)


# ---------------------------------------------------------
# Boolean distribution validation
# ---------------------------------------------------------

def test_accept_valid_boolean_distribution():

    schema = copy.deepcopy(DATASET_SCHEMA)

    schema["columns"][3]["boolean_distribution"] = [
        {"value": "yes", "count": 30},
        {"value": "no", "count": 21}
    ]

    result = validate_schema(schema)

    assert result is not None


def test_accept_empty_boolean_distribution():

    schema = copy.deepcopy(DATASET_SCHEMA)

    schema["columns"][3]["boolean_distribution"] = []

    result = validate_schema(schema)

    assert result is not None


def test_prompt_contains_boolean_distribution():

    messages = build_test_prompt()

    user_prompt = messages[-1]["content"]

    assert "boolean_distribution" in user_prompt
    assert '"value": "yes"' in user_prompt
    assert '"count": 30' in user_prompt
    assert '"value": "no"' in user_prompt
    assert '"count": 21' in user_prompt


@pytest.mark.parametrize(
    "boolean_distribution",
    [
        {"yes": 30, "no": 21},
        "invalid",
        123,
        [
            {"value": "yes"},
            {"value": "no", "count": 21}
        ],
        [
            {"value": "yes", "count": -1}
        ],
        [
            {"value": "yes", "count": True}
        ],
        [
            {"value": ["yes"], "count": 30}
        ],
        [
            {"value": {"status": "yes"}, "count": 30}
        ],
    ]
)
def test_reject_invalid_boolean_distribution(
    boolean_distribution
):

    schema = copy.deepcopy(DATASET_SCHEMA)

    schema["columns"][3][
        "boolean_distribution"
    ] = boolean_distribution

    with pytest.raises(
        ValueError,
        match="Invalid boolean_distribution"
    ):
        validate_schema(schema)


# ---------------------------------------------------------
# Date information validation
# ---------------------------------------------------------

def test_accept_valid_date_information():

    schema = copy.deepcopy(DATASET_SCHEMA)

    schema["columns"][2]["date_information"] = {
        "min_date": "2026-01-01",
        "max_date": "2026-01-30"
    }

    result = validate_schema(schema)

    assert result is not None


@pytest.mark.parametrize(
    "date_information",
    [
        [],
        "invalid",
        123,
        ["2026-01-01"],
    ]
)
def test_reject_invalid_date_information(
    date_information
):

    schema = copy.deepcopy(DATASET_SCHEMA)

    schema["columns"][2][
        "date_information"
    ] = date_information

    with pytest.raises(
        ValueError,
        match="Invalid date_information"
    ):
        validate_schema(schema)


# ---------------------------------------------------------
# Profile overview validation
# ---------------------------------------------------------

def test_accept_valid_profile_overview():

    schema = copy.deepcopy(DATASET_SCHEMA)

    schema["profile_overview"] = {
        "total_rows": 51,
        "total_columns": 4
    }

    result = validate_schema(schema)

    assert result is not None


def test_reject_invalid_profile_overview():

    schema = copy.deepcopy(DATASET_SCHEMA)
    schema["profile_overview"] = []

    with pytest.raises(
        ValueError,
        match="Invalid profile_overview"
    ):
        validate_schema(schema)


def test_reject_invalid_profile_status():

    schema = copy.deepcopy(DATASET_SCHEMA)
    schema["profile_status"] = 123

    with pytest.raises(
        ValueError,
        match="Invalid profile_status"
    ):
        validate_schema(schema)


# ---------------------------------------------------------
# Conversation history validation
# ---------------------------------------------------------

def test_validate_conversation_history_success():

    history = [
        {
            "role": "user",
            "content": "Show total revenue."
        },
        {
            "role": "assistant",
            "content": "The total revenue is 5000."
        }
    ]

    result = validate_conversation_history(history)

    assert result == history


def test_accept_empty_conversation_history():

    result = validate_conversation_history([])

    assert result == []


def test_reject_non_list_conversation_history():

    with pytest.raises(ValueError):
        validate_conversation_history("invalid")


def test_reject_invalid_history_role():

    history = [
        {
            "role": "system",
            "content": "Invalid role."
        }
    ]

    with pytest.raises(ValueError):
        validate_conversation_history(history)


def test_reject_missing_history_role():

    history = [
        {
            "content": "Show total revenue."
        }
    ]

    with pytest.raises(ValueError):
        validate_conversation_history(history)


def test_reject_missing_history_content():

    history = [
        {
            "role": "user"
        }
    ]

    with pytest.raises(ValueError):
        validate_conversation_history(history)


def test_reject_non_string_history_content():

    history = [
        {
            "role": "user",
            "content": 123
        }
    ]

    with pytest.raises(ValueError):
        validate_conversation_history(history)


def test_reject_too_many_history_messages():

    history = [
        {
            "role": "user",
            "content": f"Question {i}"
        }
        for i in range(13)
    ]

    with pytest.raises(ValueError):
        validate_conversation_history(history)


def test_reject_history_message_too_long():

    history = [
        {
            "role": "user",
            "content": "A" * 4001
        }
    ]

    with pytest.raises(ValueError):
        validate_conversation_history(history)


# ---------------------------------------------------------
# Schema information preparation
# ---------------------------------------------------------

def test_prepare_schema_information_success():

    schema = copy.deepcopy(DATASET_SCHEMA)

    result = prepare_schema_information(schema)

    assert isinstance(result, dict)
    assert "dataset_name" in result
    assert "table_name" in result
    assert "columns" in result


def test_prepare_schema_information_contains_column_names():

    schema = copy.deepcopy(DATASET_SCHEMA)

    result = prepare_schema_information(schema)

    column_names = [
        column["column_name"]
        for column in result["columns"]
    ]

    assert "order_id" in column_names
    assert "revenue" in column_names
    assert "order_date" in column_names
    assert "is_active" in column_names


def test_prepare_schema_information_contains_boolean_distribution():

    schema = copy.deepcopy(DATASET_SCHEMA)

    result = prepare_schema_information(schema)

    boolean_column = next(
        column
        for column in result["columns"]
        if column["column_name"] == "is_active"
    )

    assert boolean_column["boolean_distribution"] == [
        {"value": "yes", "count": 30},
        {"value": "no", "count": 21}
    ]


def test_prepare_schema_information_excludes_raw_sample_values():

    schema = copy.deepcopy(DATASET_SCHEMA)

    schema["columns"][0]["sample_values"] = [
        1,
        2,
        3
    ]

    result = prepare_schema_information(schema)

    column = result["columns"][0]

    assert "sample_values" not in column


# ---------------------------------------------------------
# System prompt
# ---------------------------------------------------------

def test_get_system_prompt_returns_string():

    result = get_system_prompt()

    assert isinstance(result, str)
    assert result.strip()


def test_system_prompt_contains_select_restriction():

    result = get_system_prompt()

    assert "SELECT" in result


def test_system_prompt_contains_json_instruction():

    result = get_system_prompt()

    assert "JSON" in result


# ---------------------------------------------------------
# SQL prompt construction
# ---------------------------------------------------------

def test_build_sql_prompt_success():

    messages = build_test_prompt()

    assert isinstance(messages, list)
    assert len(messages) >= 2


def test_build_sql_prompt_contains_system_message():

    messages = build_test_prompt()

    assert messages[0]["role"] == "system"


def test_build_sql_prompt_contains_user_message():

    messages = build_test_prompt()

    assert messages[-1]["role"] == "user"


def test_build_sql_prompt_contains_user_question():

    messages = build_test_prompt(
        question="What is the total revenue?"
    )

    user_prompt = messages[-1]["content"]

    assert "What is the total revenue?" in user_prompt


def test_build_sql_prompt_contains_dataset_name():

    messages = build_test_prompt()

    user_prompt = messages[-1]["content"]

    assert "test_sales_dataset" in user_prompt


def test_build_sql_prompt_contains_table_name():

    messages = build_test_prompt()

    user_prompt = messages[-1]["content"]

    assert (
        "dataset_a80679576dd147b9a33cd91bfa0df558"
        in user_prompt
    )


def test_build_sql_prompt_contains_schema_information():

    messages = build_test_prompt()

    user_prompt = messages[-1]["content"]

    assert "order_id" in user_prompt
    assert "revenue" in user_prompt
    assert "order_date" in user_prompt
    assert "is_active" in user_prompt


def test_build_sql_prompt_with_conversation_history():

    history = [
        {
            "role": "user",
            "content": "Show total revenue."
        },
        {
            "role": "assistant",
            "content": "The total revenue is 5000."
        }
    ]

    messages = build_test_prompt(
        question="Now show the average.",
        history=history
    )

    roles = [
        message["role"]
        for message in messages
    ]

    assert "system" in roles
    assert "user" in roles
    assert "assistant" in roles


def test_build_sql_prompt_without_conversation_history():

    messages = build_test_prompt(
        history=None
    )

    assert isinstance(messages, list)
    assert messages[-1]["role"] == "user"


def test_build_sql_prompt_rejects_invalid_question():

    with pytest.raises(ValueError):
        build_test_prompt(question="")


def test_build_sql_prompt_rejects_invalid_schema():

    schema = copy.deepcopy(DATASET_SCHEMA)
    schema["table_name"] = "invalid_table"

    with pytest.raises(ValueError):
        build_test_prompt(schema=schema)


def test_build_sql_prompt_rejects_invalid_history():

    history = [
        {
            "role": "system",
            "content": "Invalid role."
        }
    ]

    with pytest.raises(ValueError):
        build_test_prompt(history=history)


# ---------------------------------------------------------
# JSON serialization
# ---------------------------------------------------------

def test_schema_information_is_json_serializable():

    schema = copy.deepcopy(DATASET_SCHEMA)

    result = prepare_schema_information(schema)

    serialized = json.dumps(
        result,
        default=str
    )

    assert isinstance(serialized, str)
    assert "test_sales_dataset" in serialized
    assert "boolean_distribution" in serialized
