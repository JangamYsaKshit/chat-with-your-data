
import pytest

from backend.chatbot import data_analyst


# Sample test data
DATASET_ID = 5
USER_ID = 1

USER_QUESTION = "What is the average monthly salary?"

SAMPLE_SCHEMA = {
    "dataset_id": DATASET_ID,
    "dataset_name": "Employee Analytics",
    "table_name": "dataset_8d67d5f3aa4141358f021e01720a844f",
    "file_type": "csv",
    "total_rows": 20,
    "total_columns": 6,
    "columns": []
}

SAMPLE_SQL_RESULT = {
    "sql": (
        "SELECT AVG(Monthly_Salary_EUR) "
        "AS average_monthly_salary "
        "FROM dataset_8d67d5f3aa4141358f021e01720a844f;"
    ),
    "explanation": "Calculates the average monthly salary."
}

SAMPLE_VALIDATED_QUERY = {
    "valid": True,
    "sql": SAMPLE_SQL_RESULT["sql"],
    "table_name": SAMPLE_SCHEMA["table_name"]
}

SAMPLE_QUERY_RESULT = {
    "success": True,
    "columns": ["average_monthly_salary"],
    "rows": [{"average_monthly_salary": 3850.0}],
    "row_count": 1,
    "truncated": False,
    "max_rows": 500,
    "table_name": SAMPLE_SCHEMA["table_name"]
}

SAMPLE_FORMATTED_RESULT = SAMPLE_QUERY_RESULT

SAMPLE_AI_RESULTS = (
    "Number of returned records: 1\n"
    "average_monthly_salary: 3850.0"
)

SAMPLE_AI_ANSWER = "The average monthly salary is €3,850."


# Helper function to mock all pipeline dependencies
def mock_pipeline(monkeypatch):

    monkeypatch.setattr(
        data_analyst,
        "get_dataset_schema",
        lambda dataset_id, user_id: SAMPLE_SCHEMA
    )

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        lambda schema, question: SAMPLE_SQL_RESULT
    )

    monkeypatch.setattr(
        data_analyst,
        "validate_sql",
        lambda sql, table: SAMPLE_VALIDATED_QUERY
    )

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        lambda query: SAMPLE_QUERY_RESULT
    )

    monkeypatch.setattr(
        data_analyst,
        "format_query_results",
        lambda result: SAMPLE_FORMATTED_RESULT
    )

    monkeypatch.setattr(
        data_analyst,
        "format_results_for_ai",
        lambda result: SAMPLE_AI_RESULTS
    )

    monkeypatch.setattr(
        data_analyst,
        "generate_response",
        lambda question, explanation, results: SAMPLE_AI_ANSWER
    )


# 1. Test successful complete analysis
def test_successful_dataset_analysis(monkeypatch):

    mock_pipeline(monkeypatch)

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is True
    assert result["sql"] == SAMPLE_VALIDATED_QUERY["sql"]
    assert result["results"] == SAMPLE_FORMATTED_RESULT
    assert result["answer"] == SAMPLE_AI_ANSWER


# 2. Test empty user question
def test_empty_user_question():

    with pytest.raises(ValueError):

        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            ""
        )


# 3. Test missing user question
def test_missing_user_question():

    with pytest.raises(ValueError):

        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            None
        )


# 4. Test SQL generation failure
def test_sql_generation_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    failed_sql_result = {
        "sql": None,
        "explanation": "Unable to generate SQL."
    }

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        lambda schema, question: failed_sql_result
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert result["sql"] is None
    assert result["answer"] is None


# 5. Test dataset retrieval failure
def test_dataset_retrieval_failure(monkeypatch):

    def mock_schema_error(dataset_id, user_id):
        raise ValueError("Dataset not found.")

    monkeypatch.setattr(
        data_analyst,
        "get_dataset_schema",
        mock_schema_error
    )

    with pytest.raises(ValueError):

        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            USER_QUESTION
        )


# 6. Test SQL validation failure
def test_sql_validation_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    def mock_validation_error(sql, table):
        raise ValueError("Invalid SQL query.")

    monkeypatch.setattr(
        data_analyst,
        "validate_sql",
        mock_validation_error
    )

    with pytest.raises(ValueError):

        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            USER_QUESTION
        )


# 7. Test database execution failure
def test_query_execution_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    def mock_execution_error(query):
        raise RuntimeError("Database execution failed.")

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        mock_execution_error
    )

    with pytest.raises(RuntimeError):

        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            USER_QUESTION
        )


# 8. Test AI response generation failure
def test_ai_response_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    def mock_response_error(question, explanation, results):
        raise RuntimeError("AI response generation failed.")

    monkeypatch.setattr(
        data_analyst,
        "generate_response",
        mock_response_error
    )

    with pytest.raises(RuntimeError):

        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            USER_QUESTION
        )


# 9. Test response structure
def test_response_structure(monkeypatch):

    mock_pipeline(monkeypatch)

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    expected_keys = {
        "success",
        "message",
        "sql",
        "sql_explanation",
        "results",
        "answer"
    }

    assert set(result.keys()) == expected_keys
