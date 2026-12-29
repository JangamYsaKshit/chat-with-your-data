
import json
from types import SimpleNamespace

import pytest

from backend.chatbot import sql_generator


# --------------------------------------------------
# Test configuration
# --------------------------------------------------

SCHEMA = {
    "dataset_id": 16,
    "dataset_name": "Customer Dataset",
    "table_name": "dataset_8d67d5f3aa4141358f021e01720a844f",
    "columns": [
        {
            "column_name": "Customer_ID",
            "data_type": "int",
        },
        {
            "column_name": "Country",
            "data_type": "varchar",
        },
        {
            "column_name": "Monthly_Spend_EUR",
            "data_type": "decimal",
        },
    ],
}

USER_QUESTION = "How many customers are there in each country?"

VALID_SQL = """
SELECT Country, COUNT(*) AS customer_count
FROM dataset_8d67d5f3aa4141358f021e01720a844f
GROUP BY Country
"""

VALID_EXPLANATION = "Counts the customers in each country."


# --------------------------------------------------
# Mock Groq response helpers
# --------------------------------------------------

def create_response(content):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=content
                )
            )
        ]
    )


def create_json_response(
    sql=VALID_SQL,
    explanation=VALID_EXPLANATION,
):
    return create_response(
        json.dumps({
            "sql": sql,
            "explanation": explanation,
        })
    )


def mock_groq(monkeypatch, response=None, error=None):
    calls = []

    def fake_create(**kwargs):
        calls.append(kwargs)

        if error is not None:
            raise error

        return response or create_json_response()

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=fake_create
            )
        )
    )

    monkeypatch.setattr(
        sql_generator,
        "client",
        fake_client,
    )

    return calls


# --------------------------------------------------
# 1. SQL response parsing
# --------------------------------------------------

def test_parse_valid_sql_response():
    response = create_json_response()

    result = sql_generator._parse_sql_response(response)

    assert result["sql"].strip() == VALID_SQL.strip()
    assert result["explanation"] == VALID_EXPLANATION


def test_parse_sql_with_extra_whitespace():
    response = create_json_response(
        sql=f"  {VALID_SQL}  ",
        explanation="  Valid SQL query.  ",
    )

    result = sql_generator._parse_sql_response(response)

    assert result["sql"] == VALID_SQL.strip()
    assert result["explanation"] == "Valid SQL query."


def test_parse_null_sql_response():
    response = create_json_response(
        sql=None,
        explanation="The requested analysis cannot be generated.",
    )

    result = sql_generator._parse_sql_response(response)

    assert result["sql"] is None
    assert result["explanation"] == (
        "The requested analysis cannot be generated."
    )


def test_parse_empty_sql_as_none():
    response = create_json_response(
        sql="   ",
    )

    result = sql_generator._parse_sql_response(response)

    assert result["sql"] is None


def test_parse_empty_explanation():
    response = create_json_response(
        explanation="   ",
    )

    result = sql_generator._parse_sql_response(response)

    assert result["explanation"] == "SQL generated successfully."


# --------------------------------------------------
# 2. Invalid AI response handling
# --------------------------------------------------

def test_reject_invalid_response_structure():
    response = SimpleNamespace()

    with pytest.raises(ValueError):
        sql_generator._parse_sql_response(response)


def test_reject_empty_response():
    response = create_response("")

    with pytest.raises(ValueError):
        sql_generator._parse_sql_response(response)


def test_reject_non_string_response():
    response = create_response(None)

    with pytest.raises(ValueError):
        sql_generator._parse_sql_response(response)


def test_reject_invalid_json():
    response = create_response(
        '{"sql": "SELECT * FROM employees"'
    )

    with pytest.raises(ValueError):
        sql_generator._parse_sql_response(response)


def test_reject_non_object_json():
    response = create_response(
        '["SELECT * FROM employees"]'
    )

    with pytest.raises(ValueError):
        sql_generator._parse_sql_response(response)


def test_reject_non_string_sql():
    response = create_response(
        json.dumps({
            "sql": 123,
            "explanation": "Invalid SQL response.",
        })
    )

    with pytest.raises(ValueError):
        sql_generator._parse_sql_response(response)


def test_reject_missing_explanation():
    response = create_response(
        json.dumps({
            "sql": VALID_SQL,
        })
    )

    with pytest.raises(ValueError):
        sql_generator._parse_sql_response(response)


def test_reject_non_string_explanation():
    response = create_response(
        json.dumps({
            "sql": VALID_SQL,
            "explanation": 123,
        })
    )

    with pytest.raises(ValueError):
        sql_generator._parse_sql_response(response)


# --------------------------------------------------
# 3. Groq API request handling
# --------------------------------------------------

def test_successful_groq_request(monkeypatch):
    calls = mock_groq(
        monkeypatch,
        response=create_json_response(),
    )

    result = sql_generator._request_sql_response(
        [{"role": "user", "content": "Generate SQL"}]
    )

    assert result["sql"].strip() == VALID_SQL.strip()
    assert len(calls) == 1

    assert calls[0]["model"] == sql_generator.MODEL_NAME
    assert calls[0]["temperature"] == 0
    assert calls[0]["max_completion_tokens"] == 3000
    assert calls[0]["response_format"] == {
        "type": "json_object"
    }


def test_groq_api_failure(monkeypatch):
    mock_groq(
        monkeypatch,
        error=Exception("Simulated Groq API failure"),
    )

    with pytest.raises(RuntimeError):
        sql_generator._request_sql_response(
            [{"role": "user", "content": "Generate SQL"}]
        )


# --------------------------------------------------
# 4. SQL generation
# --------------------------------------------------

def test_generate_sql_success(monkeypatch):
    expected_messages = [
        {
            "role": "user",
            "content": "Generate SQL for customers.",
        }
    ]

    monkeypatch.setattr(
        sql_generator,
        "build_sql_prompt",
        lambda **kwargs: expected_messages,
    )

    mock_groq(
        monkeypatch,
        response=create_json_response(),
    )

    result = sql_generator.generate_sql(
        SCHEMA,
        USER_QUESTION,
    )

    assert result["sql"].strip() == VALID_SQL.strip()
    assert result["explanation"] == VALID_EXPLANATION


def test_generate_sql_with_conversation_history(monkeypatch):
    history = [
        {
            "role": "user",
            "content": "Show customer information.",
        },
        {
            "role": "assistant",
            "content": "What would you like to know?",
        },
    ]

    captured = {}

    def fake_build_prompt(**kwargs):
        captured.update(kwargs)
        return [{"role": "user", "content": "Generate SQL"}]

    monkeypatch.setattr(
        sql_generator,
        "build_sql_prompt",
        fake_build_prompt,
    )

    mock_groq(monkeypatch)

    sql_generator.generate_sql(
        SCHEMA,
        USER_QUESTION,
        conversation_history=history,
    )

    assert captured["schema"] == SCHEMA
    assert captured["user_question"] == USER_QUESTION
    assert captured["conversation_history"] == history


def test_generate_sql_reject_empty_question():
    with pytest.raises(ValueError):
        sql_generator.generate_sql(
            SCHEMA,
            "",
        )


def test_generate_sql_reject_whitespace_question():
    with pytest.raises(ValueError):
        sql_generator.generate_sql(
            SCHEMA,
            "   ",
        )


def test_generate_sql_reject_non_string_question():
    with pytest.raises(ValueError):
        sql_generator.generate_sql(
            SCHEMA,
            None,
        )


# --------------------------------------------------
# 5. SQL correction
# --------------------------------------------------

def test_correct_sql_success(monkeypatch):
    failed_sql = "SELECT Unknown_Column FROM employees"

    captured_messages = []

    def fake_build_prompt(**kwargs):
        captured_messages.extend([
            {
                "role": "system",
                "content": "Original SQL instructions.",
            },
            {
                "role": "user",
                "content": "Original question and schema.",
            },
        ])

        return captured_messages

    monkeypatch.setattr(
        sql_generator,
        "build_sql_prompt",
        fake_build_prompt,
    )

    calls = mock_groq(
        monkeypatch,
        response=create_json_response(),
    )

    result = sql_generator.correct_sql(
        schema=SCHEMA,
        user_question=USER_QUESTION,
        failed_sql=failed_sql,
        error_description="Unknown column 'Unknown_Column'.",
    )

    assert result["sql"].strip() == VALID_SQL.strip()
    assert result["explanation"] == VALID_EXPLANATION

    assert len(calls) == 1

    messages = calls[0]["messages"]

    assert any(
        message["role"] == "system"
        and "CORRECTION RULES" in message["content"]
        for message in messages
    )

    assert any(
        message["role"] == "user"
        and failed_sql in message["content"]
        for message in messages
    )


def test_correct_sql_preserves_original_question(monkeypatch):
    captured = {}

    def fake_build_prompt(**kwargs):
        captured.update(kwargs)

        return [
            {
                "role": "system",
                "content": "Original instructions.",
            },
            {
                "role": "user",
                "content": "Original schema.",
            },
        ]

    monkeypatch.setattr(
        sql_generator,
        "build_sql_prompt",
        fake_build_prompt,
    )

    mock_groq(monkeypatch)

    sql_generator.correct_sql(
        schema=SCHEMA,
        user_question=USER_QUESTION,
        failed_sql="SELECT Unknown_Column",
        error_description="Unknown column.",
    )

    assert captured["schema"] == SCHEMA
    assert captured["user_question"] == USER_QUESTION


def test_correct_sql_reject_empty_question():
    with pytest.raises(ValueError):
        sql_generator.correct_sql(
            SCHEMA,
            "",
            "SELECT * FROM employees",
            "Database error",
        )


def test_correct_sql_reject_empty_failed_sql():
    with pytest.raises(ValueError):
        sql_generator.correct_sql(
            SCHEMA,
            USER_QUESTION,
            "",
            "Database error",
        )


def test_correct_sql_reject_empty_error():
    with pytest.raises(ValueError):
        sql_generator.correct_sql(
            SCHEMA,
            USER_QUESTION,
            "SELECT * FROM employees",
            "",
        )


def test_correct_sql_truncates_long_error(monkeypatch):
    captured_messages = []

    def fake_build_prompt(**kwargs):
        return [
            {
                "role": "system",
                "content": "Original instructions.",
            },
            {
                "role": "user",
                "content": "Original schema.",
            },
        ]

    monkeypatch.setattr(
        sql_generator,
        "build_sql_prompt",
        fake_build_prompt,
    )

    def fake_request(messages):
        captured_messages.extend(messages)

        return {
            "sql": VALID_SQL.strip(),
            "explanation": VALID_EXPLANATION,
        }

    monkeypatch.setattr(
        sql_generator,
        "_request_sql_response",
        fake_request,
    )

    long_error = "E" * 1500

    sql_generator.correct_sql(
        schema=SCHEMA,
        user_question=USER_QUESTION,
        failed_sql="SELECT Unknown_Column",
        error_description=long_error,
    )

    correction_user_message = captured_messages[-1]["content"]

    assert "E" * 1000 in correction_user_message
    assert "E" * 1001 not in correction_user_message


def test_correct_sql_strips_failed_sql(monkeypatch):
    captured_messages = []

    monkeypatch.setattr(
        sql_generator,
        "build_sql_prompt",
        lambda **kwargs: [
            {
                "role": "system",
                "content": "Original instructions.",
            },
            {
                "role": "user",
                "content": "Original schema.",
            },
        ],
    )

    def fake_request(messages):
        captured_messages.extend(messages)

        return {
            "sql": VALID_SQL.strip(),
            "explanation": VALID_EXPLANATION,
        }

    monkeypatch.setattr(
        sql_generator,
        "_request_sql_response",
        fake_request,
    )

    sql_generator.correct_sql(
        schema=SCHEMA,
        user_question=USER_QUESTION,
        failed_sql="  SELECT Unknown_Column  ",
        error_description="Unknown column.",
    )

    correction_user_message = captured_messages[-1]["content"]

    assert "  SELECT Unknown_Column  " not in correction_user_message
    assert "SELECT Unknown_Column" in correction_user_message
