
import pytest
from types import SimpleNamespace

from backend.chatbot import response_generator


# Sample test data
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


# Helper function to simulate a Groq response
def create_mock_response(content):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content)
            )
        ]
    )


# 1. Test successful AI response generation
def test_successful_response_generation(monkeypatch):

    expected_response = (
        "The average monthly salary is €3,850."
    )

    def mock_create(**kwargs):
        return create_mock_response(expected_response)

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    result = response_generator.generate_response(
        USER_QUESTION,
        SQL_EXPLANATION,
        FORMATTED_RESULTS
    )

    assert result == expected_response


# 2. Test empty user question
def test_empty_user_question():

    with pytest.raises(ValueError):
        response_generator.generate_response(
            "",
            SQL_EXPLANATION,
            FORMATTED_RESULTS
        )


# 3. Test missing SQL explanation
def test_missing_sql_explanation():

    with pytest.raises(ValueError):
        response_generator.generate_response(
            USER_QUESTION,
            "",
            FORMATTED_RESULTS
        )


# 4. Test missing formatted results
def test_missing_formatted_results():

    with pytest.raises(ValueError):
        response_generator.generate_response(
            USER_QUESTION,
            SQL_EXPLANATION,
            ""
        )


# 5. Test empty AI response
def test_empty_ai_response(monkeypatch):

    def mock_create(**kwargs):
        return create_mock_response("")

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


# 6. Test Groq API error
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


# 7. Test response contains a string
def test_response_is_string(monkeypatch):

    expected_response = "The average salary is €3,850."

    def mock_create(**kwargs):
        return create_mock_response(expected_response)

    monkeypatch.setattr(
        response_generator.client.chat.completions,
        "create",
        mock_create
    )

    result = response_generator.generate_response(
        USER_QUESTION,
        SQL_EXPLANATION,
        FORMATTED_RESULTS
    )

    assert isinstance(result, str)
    assert len(result) > 0
