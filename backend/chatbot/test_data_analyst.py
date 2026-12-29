
import pytest

from backend.chatbot import data_analyst


# ============================================================
# TEST DATA
# ============================================================

DATASET_ID = 5
USER_ID = 1
CONVERSATION_ID = 101

USER_QUESTION = "What is the average monthly salary?"

TABLE_NAME = "dataset_8d67d5f3aa4141358f021e01720a844f"

SAMPLE_SCHEMA = {
    "dataset_id": DATASET_ID,
    "dataset_name": "Employee Analytics",
    "table_name": TABLE_NAME,
    "file_type": "csv",
    "total_rows": 20,
    "total_columns": 2,
    "columns": [
        {
            "column_name": "Monthly_Salary_EUR",
            "data_type": "numeric"
        },
        {
            "column_name": "Department",
            "data_type": "categorical"
        }
    ]
}

SAMPLE_SQL = (
    f"SELECT AVG(Monthly_Salary_EUR) "
    f"AS average_monthly_salary FROM {TABLE_NAME};"
)

CORRECTED_SQL = (
    f"SELECT Department, AVG(Monthly_Salary_EUR) "
    f"AS average_monthly_salary FROM {TABLE_NAME} "
    f"GROUP BY Department;"
)

SAMPLE_SQL_RESULT = {
    "sql": SAMPLE_SQL,
    "explanation": "Calculates the average monthly salary."
}

SAMPLE_VALIDATED_QUERY = {
    "valid": True,
    "sql": SAMPLE_SQL,
    "table_name": TABLE_NAME
}

SAMPLE_CORRECTED_VALIDATED_QUERY = {
    "valid": True,
    "sql": CORRECTED_SQL,
    "table_name": TABLE_NAME
}

SAMPLE_QUERY_RESULT = {
    "success": True,
    "columns": ["average_monthly_salary"],
    "rows": [
        {"average_monthly_salary": 3850.0}
    ],
    "row_count": 1,
    "truncated": False,
    "max_rows": 500,
    "table_name": TABLE_NAME
}

SAMPLE_FORMATTED_RESULT = SAMPLE_QUERY_RESULT

SAMPLE_AI_RESULTS = (
    "Number of returned records: 1\n"
    "average_monthly_salary: 3850.0"
)

SAMPLE_AI_ANSWER = "The average monthly salary is €3,850."

SAMPLE_VISUALIZATION = {
    "chart_type": "bar",
    "figure": "mock_plotly_figure"
}

SAMPLE_HISTORY = []


# ============================================================
# MOCK HELPERS
# ============================================================

def mock_pipeline(monkeypatch):
    """
    Mock all external dependencies used by data_analyst.py.

    This prevents tests from connecting to MySQL or Groq.
    """

    monkeypatch.setattr(
        data_analyst,
        "get_dataset_schema",
        lambda dataset_id, user_id: SAMPLE_SCHEMA
    )

    monkeypatch.setattr(
        data_analyst,
        "create_conversation",
        lambda **kwargs: CONVERSATION_ID
    )

    monkeypatch.setattr(
        data_analyst,
        "get_conversation_history",
        lambda **kwargs: SAMPLE_HISTORY
    )

    monkeypatch.setattr(
        data_analyst,
        "add_message",
        lambda **kwargs: None
    )

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        lambda schema, question, conversation_history=None:
            SAMPLE_SQL_RESULT
    )

    monkeypatch.setattr(
        data_analyst,
        "validate_sql",
        lambda **kwargs: SAMPLE_VALIDATED_QUERY
    )

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        lambda **kwargs: SAMPLE_QUERY_RESULT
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
        "prepare_visualization",
        lambda result, question: None
    )

    monkeypatch.setattr(
        data_analyst,
        "generate_response",
        lambda question, explanation, results:
            SAMPLE_AI_ANSWER
    )

    monkeypatch.setattr(
        data_analyst,
        "generate_conversational_response",
        lambda question: "Hello! How can I help you?"
    )

    monkeypatch.setattr(
        data_analyst,
        "correct_sql",
        lambda **kwargs: {
            "sql": CORRECTED_SQL,
            "explanation": "Corrected GROUP BY query."
        }
    )


def run_analysis(monkeypatch, **kwargs):
    """
    Run analysis with the default mocked dependencies.
    """

    mock_pipeline(monkeypatch)

    return data_analyst.analyze_dataset_question(
        dataset_id=kwargs.get("dataset_id", DATASET_ID),
        user_id=kwargs.get("user_id", USER_ID),
        user_question=kwargs.get("user_question", USER_QUESTION),
        conversation_id=kwargs.get("conversation_id")
    )


def make_mysql_1055_error():
    """
    Create a RuntimeError whose original exception
    contains MySQL error number 1055.
    """

    class MockMySQLError(Exception):

        def __init__(self):
            super().__init__(1055, "ONLY_FULL_GROUP_BY error")
            self.errno = 1055

    error = RuntimeError("Database execution failed.")
    error.orig = MockMySQLError()

    return error


def make_previous_history(sql=SAMPLE_SQL):
    return [
        {
            "role": "user",
            "content": USER_QUESTION,
            "generated_sql": None
        },
        {
            "role": "assistant",
            "content": SAMPLE_AI_ANSWER,
            "generated_sql": sql
        }
    ]


# ============================================================
# 1. INPUT VALIDATION
# ============================================================

def test_empty_user_question():
    with pytest.raises(ValueError):
        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            ""
        )


def test_missing_user_question():
    with pytest.raises(ValueError):
        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            None
        )


def test_whitespace_user_question():
    with pytest.raises(ValueError):
        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            "     "
        )


@pytest.mark.parametrize(
    "invalid_question",
    [
        123,
        [],
        {},
        True
    ]
)
def test_invalid_user_question_types(invalid_question):
    with pytest.raises(ValueError):
        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            invalid_question
        )


def test_user_question_is_stripped(monkeypatch):
    result = run_analysis(
        monkeypatch,
        user_question="  What is the average monthly salary?  "
    )

    assert result["success"] is True


# ============================================================
# 2. DATASET AND CONVERSATION INITIALIZATION
# ============================================================

def test_dataset_retrieval_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    def schema_error(dataset_id, user_id):
        raise ValueError("Dataset not found.")

    monkeypatch.setattr(
        data_analyst,
        "get_dataset_schema",
        schema_error
    )

    with pytest.raises(ValueError):
        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            USER_QUESTION
        )


def test_dataset_retrieval_receives_correct_ids(monkeypatch):

    mock_pipeline(monkeypatch)

    calls = []

    def schema_mock(dataset_id, user_id):
        calls.append((dataset_id, user_id))
        return SAMPLE_SCHEMA

    monkeypatch.setattr(
        data_analyst,
        "get_dataset_schema",
        schema_mock
    )

    data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert calls == [(DATASET_ID, USER_ID)]


def test_conversation_created_when_id_missing(monkeypatch):

    mock_pipeline(monkeypatch)

    calls = []

    def create_mock(**kwargs):
        calls.append(kwargs)
        return CONVERSATION_ID

    monkeypatch.setattr(
        data_analyst,
        "create_conversation",
        create_mock
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert len(calls) == 1
    assert calls[0]["user_id"] == USER_ID
    assert calls[0]["dataset_id"] == DATASET_ID
    assert result["conversation_id"] == CONVERSATION_ID


def test_existing_conversation_is_reused(monkeypatch):

    mock_pipeline(monkeypatch)

    calls = []

    monkeypatch.setattr(
        data_analyst,
        "create_conversation",
        lambda **kwargs: calls.append(kwargs)
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION,
        conversation_id=CONVERSATION_ID
    )

    assert calls == []
    assert result["conversation_id"] == CONVERSATION_ID


def test_conversation_history_is_retrieved(monkeypatch):

    mock_pipeline(monkeypatch)

    calls = []

    def history_mock(**kwargs):
        calls.append(kwargs)
        return SAMPLE_HISTORY

    monkeypatch.setattr(
        data_analyst,
        "get_conversation_history",
        history_mock
    )

    data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION,
        conversation_id=CONVERSATION_ID
    )

    assert len(calls) == 1
    assert calls[0]["conversation_id"] == CONVERSATION_ID
    assert calls[0]["user_id"] == USER_ID
    assert calls[0]["dataset_id"] == DATASET_ID


def test_user_question_is_saved(monkeypatch):

    mock_pipeline(monkeypatch)

    calls = []

    def add_message_mock(**kwargs):
        calls.append(kwargs)

    monkeypatch.setattr(
        data_analyst,
        "add_message",
        add_message_mock
    )

    data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION,
        conversation_id=CONVERSATION_ID
    )

    user_messages = [
        call for call in calls
        if call["role"] == "user"
    ]

    assert len(user_messages) == 1
    assert user_messages[0]["content"] == USER_QUESTION


def test_user_message_persistence_failure_propagates(monkeypatch):

    mock_pipeline(monkeypatch)

    def add_message_error(**kwargs):
        if kwargs["role"] == "user":
            raise RuntimeError("Message persistence failed.")

    monkeypatch.setattr(
        data_analyst,
        "add_message",
        add_message_error
    )

    with pytest.raises(RuntimeError):
        data_analyst.analyze_dataset_question(
            DATASET_ID,
            USER_ID,
            USER_QUESTION
        )


# ============================================================
# 3. CONVERSATION TITLE
# ============================================================

def test_conversation_title():
    assert (
        data_analyst.generate_conversation_title(
            "What is the average monthly salary?"
        )
        == "What is the average monthly salary?"
    )


def test_conversation_title_is_truncated():

    long_question = "A" * 100

    result = data_analyst.generate_conversation_title(
        long_question,
        max_length=50
    )

    assert len(result) == 50
    assert result.endswith("...")


def test_conversation_title_removes_leading_whitespace():

    result = data_analyst.generate_conversation_title(
        "   Average salary   "
    )

    assert result == "Average salary"


# ============================================================
# 4. ALLOWED COLUMN EXTRACTION
# ============================================================

def test_get_allowed_column_names():

    result = data_analyst._get_allowed_column_names(
        SAMPLE_SCHEMA
    )

    assert result == [
        "Monthly_Salary_EUR",
        "Department"
    ]


@pytest.mark.parametrize(
    "invalid_schema",
    [
        None,
        [],
        "invalid",
        {},
        {"columns": None},
        {"columns": []},
        {"columns": ["Monthly_Salary_EUR"]},
        {"columns": [{}]},
        {"columns": [{"column_name": ""}]},
        {"columns": [{"column_name": None}]}
    ]
)
def test_get_allowed_column_names_rejects_invalid_schema(
    invalid_schema
):

    with pytest.raises(ValueError):
        data_analyst._get_allowed_column_names(
            invalid_schema
        )


# ============================================================
# 5. CONVERSATIONAL MESSAGES
# ============================================================

@pytest.mark.parametrize(
    "question",
    [
        "hi",
        "Hello!",
        "hey",
        "good morning",
        "good afternoon",
        "good evening",
        "how are you?",
        "how are you doing?",
        "thanks",
        "thank you",
        "bye",
        "goodbye",
        "who are you?",
        "what can you do?",
        "how can you help me?",
        "help",
        "how do I upload my dataset?"
    ]
)
def test_conversational_message_detection(question):

    assert (
        data_analyst._is_conversational_message(question)
        is True
    )


@pytest.mark.parametrize(
    "question",
    [
        USER_QUESTION,
        "Show average salary by department",
        "Which department has the highest salary?",
        "Create a bar chart of monthly salary"
    ]
)
def test_data_questions_are_not_conversational(question):

    assert (
        data_analyst._is_conversational_message(question)
        is False
    )


def test_conversational_message_skips_sql_generation(monkeypatch):

    mock_pipeline(monkeypatch)

    calls = []

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        lambda *args, **kwargs: calls.append(args)
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        "Hello"
    )

    assert result["success"] is True
    assert result["sql"] is None
    assert result["answer"] == "Hello! How can I help you?"
    assert calls == []


def test_conversational_response_is_saved(monkeypatch):

    mock_pipeline(monkeypatch)

    calls = []

    monkeypatch.setattr(
        data_analyst,
        "add_message",
        lambda **kwargs: calls.append(kwargs)
    )

    data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        "Hello"
    )

    assistant_messages = [
        call for call in calls
        if call["role"] == "assistant"
    ]

    assert len(assistant_messages) == 1
    assert (
        assistant_messages[0]["content"]
        == "Hello! How can I help you?"
    )


def test_empty_conversational_response_returns_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "generate_conversational_response",
        lambda question: "   "
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        "Hello"
    )

    assert result["success"] is False
    assert result["answer"] is None
    assert "trouble responding" in result["message"]


def test_conversational_response_exception_returns_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    def response_error(question):
        raise RuntimeError("AI unavailable.")

    monkeypatch.setattr(
        data_analyst,
        "generate_conversational_response",
        response_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        "Hello"
    )

    assert result["success"] is False
    assert result["answer"] is None


# ============================================================
# 6. SQL GENERATION
# ============================================================

def test_successful_dataset_analysis(monkeypatch):

    result = run_analysis(monkeypatch)

    assert result["success"] is True
    assert result["sql"] == SAMPLE_SQL
    assert result["results"] == SAMPLE_FORMATTED_RESULT
    assert result["answer"] == SAMPLE_AI_ANSWER
    assert result["conversation_id"] == CONVERSATION_ID


def test_sql_generation_failure_returns_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        lambda *args, **kwargs: {
            "sql": None,
            "explanation": "Unable to generate SQL."
        }
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert result["sql"] is None
    assert result["answer"] is None
    assert result["message"] == "Unable to generate SQL."


def test_sql_generator_returns_invalid_type(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        lambda *args, **kwargs: "invalid response"
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert "invalid response" in result["message"].lower()


def test_sql_generator_returns_empty_dictionary(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        lambda *args, **kwargs: {}
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert result["sql"] is None


def test_sql_generator_value_error(monkeypatch):

    mock_pipeline(monkeypatch)

    def generation_error(*args, **kwargs):
        raise ValueError("Invalid SQL request.")

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        generation_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert result["message"] == "Invalid SQL request."


def test_sql_generator_runtime_error(monkeypatch):

    mock_pipeline(monkeypatch)

    def generation_error(*args, **kwargs):
        raise RuntimeError("AI service unavailable.")

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        generation_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert result["message"] == "AI service unavailable."


def test_unexpected_sql_generation_error(monkeypatch):

    mock_pipeline(monkeypatch)

    def generation_error(*args, **kwargs):
        raise TypeError("Unexpected internal error.")

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        generation_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert (
        result["message"]
        == "An unexpected error occurred while generating SQL."
    )


def test_sql_generation_receives_conversation_history(monkeypatch):

    mock_pipeline(monkeypatch)

    history = [
        {
            "role": "user",
            "content": "Show average salary."
        }
    ]

    monkeypatch.setattr(
        data_analyst,
        "get_conversation_history",
        lambda **kwargs: history
    )

    calls = []

    def generate_mock(
        schema,
        question,
        conversation_history=None
    ):
        calls.append(conversation_history)
        return SAMPLE_SQL_RESULT

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        generate_mock
    )

    data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION,
        conversation_id=CONVERSATION_ID
    )

    assert calls == [history]


# ============================================================
# 7. SQL VALIDATION AND EXECUTION
# ============================================================

def test_sql_validation_failure_returns_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    def validation_error(**kwargs):
        raise ValueError("Invalid SQL query.")

    monkeypatch.setattr(
        data_analyst,
        "validate_sql",
        validation_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert result["answer"] is None
    assert result["sql"] == SAMPLE_SQL
    assert "could not be executed" in result["message"]


def test_query_execution_failure_returns_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    def execution_error(**kwargs):
        raise RuntimeError("Database execution failed.")

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        execution_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert result["sql"] == SAMPLE_SQL
    assert result["results"] is None
    assert result["answer"] is None


def test_unexpected_query_execution_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    def execution_error(**kwargs):
        raise TypeError("Unexpected database error.")

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        execution_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert (
        result["message"]
        == "An unexpected error occurred while executing the query."
    )


def test_sql_validation_receives_allowed_columns(monkeypatch):

    mock_pipeline(monkeypatch)

    calls = []

    def validation_mock(**kwargs):
        calls.append(kwargs)
        return SAMPLE_VALIDATED_QUERY

    monkeypatch.setattr(
        data_analyst,
        "validate_sql",
        validation_mock
    )

    data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert len(calls) == 1
    assert calls[0]["allowed_table"] == TABLE_NAME
    assert calls[0]["allowed_columns"] == [
        "Monthly_Salary_EUR",
        "Department"
    ]


def test_execution_receives_dataset_and_user_ids(monkeypatch):

    mock_pipeline(monkeypatch)

    calls = []

    def execution_mock(**kwargs):
        calls.append(kwargs)
        return SAMPLE_QUERY_RESULT

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        execution_mock
    )

    data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert len(calls) == 1
    assert calls[0]["dataset_id"] == DATASET_ID
    assert calls[0]["user_id"] == USER_ID


# ============================================================
# 8. MYSQL ERROR 1055 AND SQL CORRECTION
# ============================================================

def test_mysql_1055_error_detection():

    error = make_mysql_1055_error()

    assert data_analyst._is_group_by_error(error) is True


def test_non_1055_error_detection():

    error = RuntimeError("Other database error.")

    assert data_analyst._is_group_by_error(error) is False


def test_mysql_error_number_from_original_exception():

    error = make_mysql_1055_error()

    assert (
        data_analyst._get_mysql_error_number(error)
        == 1055
    )


def test_mysql_error_number_from_exception_arguments():

    error = RuntimeError(1055, "GROUP BY error")

    assert (
        data_analyst._get_mysql_error_number(error)
        == 1055
    )


def test_mysql_error_number_from_exception_cause():

    original = RuntimeError(1055, "GROUP BY error")
    wrapped = RuntimeError("Wrapped error")
    wrapped.__cause__ = original

    assert (
        data_analyst._get_mysql_error_number(wrapped)
        == 1055
    )


def test_mysql_error_number_returns_none_for_other_error():

    error = RuntimeError("Unknown database error.")

    assert (
        data_analyst._get_mysql_error_number(error)
        is None
    )


def test_mysql_1055_triggers_one_sql_correction(monkeypatch):

    mock_pipeline(monkeypatch)

    execution_calls = []
    correction_calls = []

    def execution_mock(**kwargs):

        execution_calls.append(kwargs)

        if len(execution_calls) == 1:
            raise make_mysql_1055_error()

        return SAMPLE_QUERY_RESULT

    def correction_mock(**kwargs):

        correction_calls.append(kwargs)

        return {
            "sql": CORRECTED_SQL,
            "explanation": "Corrected GROUP BY query."
        }

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        execution_mock
    )

    monkeypatch.setattr(
        data_analyst,
        "correct_sql",
        correction_mock
    )

    monkeypatch.setattr(
        data_analyst,
        "validate_sql",
        lambda **kwargs: {
            "valid": True,
            "sql": kwargs["sql_query"],
            "table_name": TABLE_NAME
        }
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is True
    assert result["sql"] == CORRECTED_SQL
    assert len(execution_calls) == 2
    assert len(correction_calls) == 1


def test_non_1055_error_does_not_trigger_correction(monkeypatch):

    mock_pipeline(monkeypatch)

    correction_calls = []

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        lambda **kwargs: (_ for _ in ()).throw(
            RuntimeError("Database connection error.")
        )
    )

    monkeypatch.setattr(
        data_analyst,
        "correct_sql",
        lambda **kwargs: correction_calls.append(kwargs)
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert correction_calls == []


def test_corrected_sql_is_validated_before_execution(monkeypatch):

    mock_pipeline(monkeypatch)

    validation_calls = []
    execution_calls = []

    def validation_mock(**kwargs):

        validation_calls.append(kwargs)

        return {
            "valid": True,
            "sql": kwargs["sql_query"],
            "table_name": TABLE_NAME
        }

    def execution_mock(**kwargs):

        execution_calls.append(kwargs)

        if len(execution_calls) == 1:
            raise make_mysql_1055_error()

        return SAMPLE_QUERY_RESULT

    monkeypatch.setattr(
        data_analyst,
        "validate_sql",
        validation_mock
    )

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        execution_mock
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is True
    assert len(validation_calls) == 2
    assert validation_calls[1]["sql_query"] == CORRECTED_SQL


def test_corrected_sql_missing_returns_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        lambda **kwargs: (_ for _ in ()).throw(
            make_mysql_1055_error()
        )
    )

    monkeypatch.setattr(
        data_analyst,
        "correct_sql",
        lambda **kwargs: {
            "sql": None,
            "explanation": "Unable to correct query."
        }
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert result["answer"] is None


def test_corrected_sql_validation_failure_returns_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    execution_calls = []

    def execution_mock(**kwargs):

        execution_calls.append(kwargs)

        raise make_mysql_1055_error()

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        execution_mock
    )

    monkeypatch.setattr(
        data_analyst,
        "correct_sql",
        lambda **kwargs: {
            "sql": CORRECTED_SQL,
            "explanation": "Corrected query."
        }
    )

    validation_calls = []

    def validation_mock(**kwargs):

        validation_calls.append(kwargs)

        if len(validation_calls) == 2:
            raise ValueError("Corrected SQL is invalid.")

        return SAMPLE_VALIDATED_QUERY

    monkeypatch.setattr(
        data_analyst,
        "validate_sql",
        validation_mock
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert len(validation_calls) == 2
    assert len(execution_calls) == 1


def test_corrected_sql_execution_failure_is_not_retried_again(
    monkeypatch
):

    mock_pipeline(monkeypatch)

    execution_calls = []
    correction_calls = []

    def execution_mock(**kwargs):

        execution_calls.append(kwargs)

        raise make_mysql_1055_error()

    def correction_mock(**kwargs):

        correction_calls.append(kwargs)

        return {
            "sql": CORRECTED_SQL,
            "explanation": "Corrected query."
        }

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        execution_mock
    )

    monkeypatch.setattr(
        data_analyst,
        "correct_sql",
        correction_mock
    )

    monkeypatch.setattr(
        data_analyst,
        "validate_sql",
        lambda **kwargs: {
            "valid": True,
            "sql": kwargs["sql_query"],
            "table_name": TABLE_NAME
        }
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert len(execution_calls) == 2
    assert len(correction_calls) == 1


def test_correct_sql_exception_returns_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        lambda **kwargs: (_ for _ in ()).throw(
            make_mysql_1055_error()
        )
    )

    def correction_error(**kwargs):
        raise RuntimeError("Correction service unavailable.")

    monkeypatch.setattr(
        data_analyst,
        "correct_sql",
        correction_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False


# ============================================================
# 9. RESULT FORMATTING
# ============================================================

def test_result_formatting_failure_returns_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    def formatting_error(result):
        raise ValueError("Formatting failed.")

    monkeypatch.setattr(
        data_analyst,
        "format_query_results",
        formatting_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert result["sql"] == SAMPLE_SQL
    assert result["results"] is None
    assert "could not be formatted" in result["message"]


def test_ai_result_formatting_failure_returns_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    def formatting_error(result):
        raise RuntimeError("AI formatting failed.")

    monkeypatch.setattr(
        data_analyst,
        "format_results_for_ai",
        formatting_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is False
    assert result["sql"] == SAMPLE_SQL


# ============================================================
# 10. VISUALIZATION
# ============================================================

def test_visualization_success(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "prepare_visualization",
        lambda result, question: SAMPLE_VISUALIZATION
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is True
    assert result["visualization"] == SAMPLE_VISUALIZATION


def test_visualization_failure_does_not_fail_analysis(monkeypatch):

    mock_pipeline(monkeypatch)

    def visualization_error(result, question):
        raise RuntimeError("Chart generation failed.")

    monkeypatch.setattr(
        data_analyst,
        "prepare_visualization",
        visualization_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is True
    assert result["results"] == SAMPLE_FORMATTED_RESULT
    assert result["answer"] == SAMPLE_AI_ANSWER
    assert result["visualization"] is None


def test_visualization_metadata_extraction():

    result = data_analyst._get_visualization_metadata(
        SAMPLE_VISUALIZATION
    )

    assert result == {"chart_type": "bar"}


@pytest.mark.parametrize(
    "visualization",
    [
        None,
        [],
        "bar",
        {},
        {"chart_type": None},
        {"chart_type": ""},
        {"chart_type": 123}
    ]
)
def test_invalid_visualization_metadata_returns_none(
    visualization
):

    result = data_analyst._get_visualization_metadata(
        visualization
    )

    assert result is None


# ============================================================
# 11. PREVIOUS RESULT VISUALIZATION
# ============================================================

@pytest.mark.parametrize(
    "question",
    [
        "Visualize previous results",
        "Create a chart from the previous results",
        "Make a chart from the last results",
        "Visualize the last query",
        "Create a chart using the previous results",
        "Turn previous results into a chart",
        "Visualize prior analysis"
    ]
)
def test_previous_visualization_request_detection(question):

    assert (
        data_analyst._is_visualization_request(question)
        is True
    )


@pytest.mark.parametrize(
    "question",
    [
        USER_QUESTION,
        "Create a bar chart of average salary",
        "Show salary by department",
        "What is the highest salary?"
    ]
)
def test_new_data_question_is_not_previous_visualization_request(
    question
):

    assert (
        data_analyst._is_visualization_request(question)
        is False
    )


def test_previous_sql_is_retrieved():

    history = make_previous_history()

    result = data_analyst._get_previous_successful_sql(
        history
    )

    assert result == SAMPLE_SQL


def test_previous_sql_returns_none_without_sql():

    history = [
        {
            "role": "user",
            "content": USER_QUESTION,
            "generated_sql": None
        },
        {
            "role": "assistant",
            "content": "Hello!",
            "generated_sql": None
        }
    ]

    result = data_analyst._get_previous_successful_sql(
        history
    )

    assert result is None


def test_previous_sql_skips_messages_without_sql():

    history = [
        {
            "role": "assistant",
            "content": "Earlier successful answer.",
            "generated_sql": SAMPLE_SQL
        },
        {
            "role": "assistant",
            "content": "A later failure.",
            "generated_sql": None
        }
    ]

    result = data_analyst._get_previous_successful_sql(
        history
    )

    # Current implementation searches backward until it finds SQL.
    assert result == SAMPLE_SQL


def test_previous_visualization_without_history_returns_failure(
    monkeypatch
):

    mock_pipeline(monkeypatch)

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        "Visualize previous results"
    )

    assert result["success"] is False
    assert result["sql"] is None
    assert result["visualization"] is None
    assert "previous successful query" in result["message"]


def test_previous_visualization_reuses_saved_sql(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "get_conversation_history",
        lambda **kwargs: make_previous_history()
    )

    monkeypatch.setattr(
        data_analyst,
        "prepare_visualization",
        lambda result, question: SAMPLE_VISUALIZATION
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        "Visualize previous results",
        conversation_id=CONVERSATION_ID
    )

    assert result["success"] is True
    assert result["sql"] == SAMPLE_SQL
    assert result["visualization"] == SAMPLE_VISUALIZATION


def test_previous_visualization_revalidates_saved_sql(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "get_conversation_history",
        lambda **kwargs: make_previous_history()
    )

    calls = []

    def validation_mock(**kwargs):
        calls.append(kwargs)
        return SAMPLE_VALIDATED_QUERY

    monkeypatch.setattr(
        data_analyst,
        "validate_sql",
        validation_mock
    )

    data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        "Visualize previous results",
        conversation_id=CONVERSATION_ID
    )

    assert len(calls) == 1
    assert calls[0]["sql_query"] == SAMPLE_SQL


def test_previous_visualization_execution_failure(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "get_conversation_history",
        lambda **kwargs: make_previous_history()
    )

    def execution_error(**kwargs):
        raise RuntimeError("Database unavailable.")

    monkeypatch.setattr(
        data_analyst,
        "execute_query",
        execution_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        "Visualize previous results",
        conversation_id=CONVERSATION_ID
    )

    assert result["success"] is False
    assert result["results"] is None
    assert "couldn't reuse" in result["message"]


def test_previous_visualization_without_suitable_chart(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "get_conversation_history",
        lambda **kwargs: make_previous_history()
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        "Visualize previous results",
        conversation_id=CONVERSATION_ID
    )

    assert result["success"] is False
    assert result["sql"] == SAMPLE_SQL
    assert result["results"] == SAMPLE_FORMATTED_RESULT
    assert result["visualization"] is None


# ============================================================
# 12. AI RESPONSE GENERATION
# ============================================================

def test_ai_response_failure_does_not_fail_query(monkeypatch):

    mock_pipeline(monkeypatch)

    def response_error(question, explanation, results):
        raise RuntimeError("AI response generation failed.")

    monkeypatch.setattr(
        data_analyst,
        "generate_response",
        response_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is True
    assert result["sql"] == SAMPLE_SQL
    assert result["results"] == SAMPLE_FORMATTED_RESULT
    assert result["answer"] is None
    assert "query succeeded" in result["message"]


@pytest.mark.parametrize(
    "invalid_answer",
    [
        None,
        "",
        "   ",
        123,
        {}
    ]
)
def test_invalid_ai_answer_does_not_fail_query(
    monkeypatch,
    invalid_answer
):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "generate_response",
        lambda *args: invalid_answer
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is True
    assert result["answer"] is None
    assert result["results"] == SAMPLE_FORMATTED_RESULT


def test_ai_answer_is_stripped(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "generate_response",
        lambda *args: "  Answer with whitespace.  "
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["answer"] == "Answer with whitespace."


# ============================================================
# 13. MESSAGE PERSISTENCE
# ============================================================

def test_assistant_message_is_saved_with_sql_and_results(
    monkeypatch
):

    mock_pipeline(monkeypatch)

    calls = []

    monkeypatch.setattr(
        data_analyst,
        "add_message",
        lambda **kwargs: calls.append(kwargs)
    )

    data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assistant_messages = [
        call for call in calls
        if call["role"] == "assistant"
    ]

    assert len(assistant_messages) == 1

    saved_message = assistant_messages[0]

    assert saved_message["generated_sql"] == SAMPLE_SQL
    assert saved_message["query_results"] == SAMPLE_FORMATTED_RESULT
    assert saved_message["content"] == SAMPLE_AI_ANSWER


def test_assistant_message_persistence_failure_is_swallowed(
    monkeypatch
):

    mock_pipeline(monkeypatch)

    def add_message_error(**kwargs):

        if kwargs["role"] == "assistant":
            raise RuntimeError("Assistant message could not be saved.")

    monkeypatch.setattr(
        data_analyst,
        "add_message",
        add_message_error
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert result["success"] is True
    assert result["answer"] == SAMPLE_AI_ANSWER


def test_visualization_metadata_is_saved(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "prepare_visualization",
        lambda result, question: SAMPLE_VISUALIZATION
    )

    calls = []

    monkeypatch.setattr(
        data_analyst,
        "add_message",
        lambda **kwargs: calls.append(kwargs)
    )

    data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assistant_messages = [
        call for call in calls
        if call["role"] == "assistant"
    ]

    assert len(assistant_messages) == 1

    assert (
        assistant_messages[0]["visualization_metadata"]
        == {"chart_type": "bar"}
    )


# ============================================================
# 14. RESPONSE STRUCTURE
# ============================================================

EXPECTED_RESPONSE_KEYS = {
    "success",
    "message",
    "sql",
    "sql_explanation",
    "results",
    "answer",
    "visualization",
    "conversation_id"
}


def test_success_response_structure(monkeypatch):

    result = run_analysis(monkeypatch)

    assert set(result.keys()) == EXPECTED_RESPONSE_KEYS


def test_failure_response_structure(monkeypatch):

    mock_pipeline(monkeypatch)

    monkeypatch.setattr(
        data_analyst,
        "generate_sql",
        lambda *args, **kwargs: {
            "sql": None,
            "explanation": "Unable to generate SQL."
        }
    )

    result = data_analyst.analyze_dataset_question(
        DATASET_ID,
        USER_ID,
        USER_QUESTION
    )

    assert set(result.keys()) == EXPECTED_RESPONSE_KEYS


def test_failure_response_values():

    result = data_analyst._failure_response(
        "Test failure.",
        CONVERSATION_ID
    )

    assert result["success"] is False
    assert result["message"] == "Test failure."
    assert result["sql"] is None
    assert result["sql_explanation"] is None
    assert result["results"] is None
    assert result["answer"] is None
    assert result["visualization"] is None
    assert result["conversation_id"] == CONVERSATION_ID
