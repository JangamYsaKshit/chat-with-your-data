
import pytest
from types import SimpleNamespace

from backend.chatbot import response_generator


# ============================================================
# SAMPLE TEST DATA
# ============================================================

USER_QUESTION = "What is the average monthly salary?"

SQL_EXPLANATION = (
    "Calculates the average of Monthly_Salary_EUR "
    "across all employees."
)

FORMATTED_RESULTS = """
Columns: average_monthly_salary
Number of returned records: 1
Query Results:
Record 1: average_monthly_salary: 3850
"""


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def create_mock_response(content):
    """Create a simulated Groq API response."""

    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content)
            )
        ]
    )


def mock_successful_api(monkeypatch, content):
    """Mock a successful Groq API response."""

    def mock_create(**kwargs):
        return create_mock_response(content)

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )


# ============================================================
# 1. SUCCESSFUL RESPONSE GENERATION
# ============================================================

def test_successful_response_generation(monkeypatch):

    expected_response = (
        "The average monthly salary is €3,850."
    )

    mock_successful_api(monkeypatch, expected_response)

    result = response_generator.generate_response(
        USER_QUESTION,
        SQL_EXPLANATION,
        FORMATTED_RESULTS
    )

    assert result == expected_response


def test_response_is_string(monkeypatch):

    mock_successful_api(
        monkeypatch,
        "The average salary is €3,850."
    )

    result = response_generator.generate_response(
        USER_QUESTION,
        SQL_EXPLANATION,
        FORMATTED_RESULTS
    )

    assert isinstance(result, str)
    assert len(result) > 0


def test_response_whitespace_is_removed(monkeypatch):

    mock_successful_api(
        monkeypatch,
        "  The average salary is €3,850.  "
    )

    result = response_generator.generate_response(
        USER_QUESTION,
        SQL_EXPLANATION,
        FORMATTED_RESULTS
    )

    assert result == "The average salary is €3,850."


# ============================================================
# 2. INPUT VALIDATION
# ============================================================

def test_empty_user_question():

    with pytest.raises(ValueError):

        response_generator.generate_response(
            "",
            SQL_EXPLANATION,
            FORMATTED_RESULTS
        )


def test_whitespace_user_question():

    with pytest.raises(ValueError):

        response_generator.generate_response(
            "   ",
            SQL_EXPLANATION,
            FORMATTED_RESULTS
        )


def test_invalid_user_question_type():

    with pytest.raises(ValueError):

        response_generator.generate_response(
            123,
            SQL_EXPLANATION,
            FORMATTED_RESULTS
        )


def test_missing_sql_explanation():

    with pytest.raises(ValueError):

        response_generator.generate_response(
            USER_QUESTION,
            "",
            FORMATTED_RESULTS
        )


def test_invalid_sql_explanation_type():

    with pytest.raises(ValueError):

        response_generator.generate_response(
            USER_QUESTION,
            None,
            FORMATTED_RESULTS
        )


def test_missing_formatted_results():

    with pytest.raises(ValueError):

        response_generator.generate_response(
            USER_QUESTION,
            SQL_EXPLANATION,
            ""
        )


def test_none_formatted_results():

    with pytest.raises(ValueError):

        response_generator.generate_response(
            USER_QUESTION,
            SQL_EXPLANATION,
            None
        )


def test_invalid_formatted_results_type():

    with pytest.raises(ValueError):

        response_generator.generate_response(
            USER_QUESTION,
            SQL_EXPLANATION,
            {"results": 3850}
        )


# ============================================================
# 3. INPUT LENGTH VALIDATION
# ============================================================

def test_oversized_user_question():

    oversized_question = (
        "A" * (response_generator.MAX_QUESTION_LENGTH + 1)
    )

    with pytest.raises(ValueError):

        response_generator.generate_response(
            oversized_question,
            SQL_EXPLANATION,
            FORMATTED_RESULTS
        )


def test_oversized_sql_explanation():

    oversized_explanation = (
        "A" * (response_generator.MAX_EXPLANATION_LENGTH + 1)
    )

    with pytest.raises(ValueError):

        response_generator.generate_response(
            USER_QUESTION,
            oversized_explanation,
            FORMATTED_RESULTS
        )


def test_oversized_formatted_results():

    oversized_results = (
        "A" * (response_generator.MAX_RESULTS_LENGTH + 1)
    )

    with pytest.raises(ValueError):

        response_generator.generate_response(
            USER_QUESTION,
            SQL_EXPLANATION,
            oversized_results
        )


# ============================================================
# 4. AI RESPONSE VALIDATION
# ============================================================

def test_empty_ai_response(monkeypatch):

    mock_successful_api(monkeypatch, "")

    with pytest.raises(RuntimeError):

        response_generator.generate_response(
            USER_QUESTION,
            SQL_EXPLANATION,
            FORMATTED_RESULTS
        )


def test_whitespace_ai_response(monkeypatch):

    mock_successful_api(monkeypatch, "   ")

    with pytest.raises(RuntimeError):

        response_generator.generate_response(
            USER_QUESTION,
            SQL_EXPLANATION,
            FORMATTED_RESULTS
        )


def test_missing_response_choices(monkeypatch):

    def mock_create(**kwargs):
        return SimpleNamespace(choices=[])

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    with pytest.raises(RuntimeError):

        response_generator.generate_response(
            USER_QUESTION,
            SQL_EXPLANATION,
            FORMATTED_RESULTS
        )


def test_missing_response_message(monkeypatch):

    def mock_create(**kwargs):
        return SimpleNamespace(
            choices=[
                SimpleNamespace(message=None)
            ]
        )

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    with pytest.raises(RuntimeError):

        response_generator.generate_response(
            USER_QUESTION,
            SQL_EXPLANATION,
            FORMATTED_RESULTS
        )


def test_missing_response_content(monkeypatch):

    def mock_create(**kwargs):
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=None)
                )
            ]
        )

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    with pytest.raises(RuntimeError):

        response_generator.generate_response(
            USER_QUESTION,
            SQL_EXPLANATION,
            FORMATTED_RESULTS
        )


# ============================================================
# 5. GROQ API CONFIGURATION
# ============================================================

def test_correct_model_is_used(monkeypatch):

    captured_arguments = {}

    def mock_create(**kwargs):

        captured_arguments.update(kwargs)

        return create_mock_response("Test response.")

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    response_generator.generate_response(
        USER_QUESTION,
        SQL_EXPLANATION,
        FORMATTED_RESULTS
    )

    assert captured_arguments["model"] == (
        response_generator.MODEL_NAME
    )


def test_correct_analysis_parameters(monkeypatch):

    captured_arguments = {}

    def mock_create(**kwargs):

        captured_arguments.update(kwargs)

        return create_mock_response("Test response.")

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    response_generator.generate_response(
        USER_QUESTION,
        SQL_EXPLANATION,
        FORMATTED_RESULTS
    )

    assert captured_arguments["temperature"] == 0.2

    assert captured_arguments["max_completion_tokens"] == (
        response_generator.MAX_ANALYSIS_TOKENS
    )


def test_prompt_contains_user_inputs(monkeypatch):

    captured_arguments = {}

    def mock_create(**kwargs):

        captured_arguments.update(kwargs)

        return create_mock_response("Test response.")

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    response_generator.generate_response(
        USER_QUESTION,
        SQL_EXPLANATION,
        FORMATTED_RESULTS
    )

    messages = captured_arguments["messages"]

    assert len(messages) == 2

    user_prompt = messages[1]["content"]

    assert USER_QUESTION in user_prompt
    assert SQL_EXPLANATION in user_prompt
    assert FORMATTED_RESULTS.strip() in user_prompt


def test_system_prompt_contains_security_rules(monkeypatch):

    captured_arguments = {}

    def mock_create(**kwargs):

        captured_arguments.update(kwargs)

        return create_mock_response("Test response.")

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    response_generator.generate_response(
        USER_QUESTION,
        SQL_EXPLANATION,
        FORMATTED_RESULTS
    )

    system_prompt = captured_arguments["messages"][0]["content"]

    assert "untrusted input" in system_prompt
    assert "Never reveal" in system_prompt
    assert "Do not generate another SQL query" in system_prompt


# ============================================================
# 6. GROQ API ERROR HANDLING
# ============================================================

def test_groq_api_error(monkeypatch):

    def mock_create(**kwargs):
        raise Exception("Simulated API error")

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    with pytest.raises(RuntimeError):

        response_generator.generate_response(
            USER_QUESTION,
            SQL_EXPLANATION,
            FORMATTED_RESULTS
        )


# ============================================================
# 7. CONVERSATIONAL RESPONSE
# ============================================================

def test_successful_conversational_response(monkeypatch):

    expected_response = (
        "Hello! How can I help you today?"
    )

    mock_successful_api(monkeypatch, expected_response)

    result = response_generator.generate_conversational_response(
        "Hello"
    )

    assert result == expected_response


def test_conversational_response_empty_question():

    with pytest.raises(ValueError):

        response_generator.generate_conversational_response("")


def test_conversational_response_whitespace_question():

    with pytest.raises(ValueError):

        response_generator.generate_conversational_response("   ")


def test_conversational_response_invalid_type():

    with pytest.raises(ValueError):

        response_generator.generate_conversational_response(123)


def test_conversational_response_length_validation():

    oversized_question = (
        "A" * (response_generator.MAX_QUESTION_LENGTH + 1)
    )

    with pytest.raises(ValueError):

        response_generator.generate_conversational_response(
            oversized_question
        )


def test_conversational_response_api_error(monkeypatch):

    def mock_create(**kwargs):
        raise Exception("Simulated API error")

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    with pytest.raises(RuntimeError):

        response_generator.generate_conversational_response(
            "Hello"
        )


def test_conversational_response_parameters(monkeypatch):

    captured_arguments = {}

    def mock_create(**kwargs):

        captured_arguments.update(kwargs)

        return create_mock_response("Hello!")

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    response_generator.generate_conversational_response(
        "Hello"
    )

    assert captured_arguments["model"] == (
        response_generator.MODEL_NAME
    )

    assert captured_arguments["temperature"] == 0.5

    assert captured_arguments["max_completion_tokens"] == (
        response_generator.MAX_CONVERSATION_TOKENS
    )


def test_conversational_prompt_contains_platform_information(
    monkeypatch
):

    captured_arguments = {}

    def mock_create(**kwargs):

        captured_arguments.update(kwargs)

        return create_mock_response("Hello!")

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    response_generator.generate_conversational_response(
        "What can you do?"
    )

    system_prompt = captured_arguments["messages"][0]["content"]

    assert "CSV and Excel" in system_prompt
    assert "AI Data Analyst" in system_prompt
    assert "Do not generate SQL" in system_prompt
