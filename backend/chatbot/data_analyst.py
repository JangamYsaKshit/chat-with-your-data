
import logging
import re

from backend.chatbot.schema_retriever import get_dataset_schema

from backend.chatbot.sql_generator import (
    generate_sql,
    correct_sql
)

from backend.chatbot.sql_validator import validate_sql
from backend.chatbot.query_executor import execute_query

from backend.chatbot.result_formatter import (
    format_query_results,
    format_results_for_ai
)

from backend.chatbot.response_generator import (
    generate_response,
    generate_conversational_response
)

from backend.chatbot.visualization import prepare_visualization

from backend.chatbot.conversation_manager import (
    create_conversation,
    add_message,
    get_conversation_history
)


logger = logging.getLogger(__name__)


# ============================================================
# 1. DATASET SCHEMA HELPERS
# ============================================================

def _get_allowed_column_names(schema):
    """
    Extract trusted column names from the retrieved dataset schema.
    """

    if not isinstance(schema, dict):
        raise ValueError("Invalid dataset schema.")

    columns = schema.get("columns")

    if not isinstance(columns, list) or not columns:
        raise ValueError("Dataset columns are unavailable.")

    allowed_columns = []

    for column in columns:

        if not isinstance(column, dict):
            raise ValueError("Invalid dataset column information.")

        column_name = column.get("column_name")

        if not isinstance(column_name, str) or not column_name.strip():
            raise ValueError("Invalid dataset column information.")

        allowed_columns.append(column_name)

    return allowed_columns


def generate_conversation_title(user_question, max_length=50):
    title = user_question.strip()

    if len(title) > max_length:
        title = title[:max_length - 3].rstrip() + "..."

    return title


def _get_visualization_metadata(visualization):
    """
    Extract JSON-safe metadata from a generated visualization.

    Only the chart type is stored. The Plotly figure itself is
    regenerated later from the saved query results.
    """

    if not isinstance(visualization, dict):
        return None

    chart_type = visualization.get("chart_type")

    if not isinstance(chart_type, str) or not chart_type.strip():
        return None

    return {
        "chart_type": chart_type.strip().lower()
    }


# ============================================================
# 2. CONVERSATION PERSISTENCE
# ============================================================

def _save_assistant_message(
    conversation_id,
    user_id,
    dataset_id,
    content,
    generated_sql=None,
    query_results=None,
    visualization_metadata=None
):
    """
    Save an assistant message, including its SQL, query results,
    and optional visualization metadata.
    """

    try:
        add_message(
            conversation_id=conversation_id,
            user_id=user_id,
            dataset_id=dataset_id,
            role="assistant",
            content=content,
            generated_sql=generated_sql,
            query_results=query_results,
            visualization_metadata=visualization_metadata
        )

    except Exception:
        logger.exception("Could not save assistant message.")


# ============================================================
# 3. RESPONSE HELPERS
# ============================================================

def _failure_response(message, conversation_id, sql=None):
    return {
        "success": False,
        "message": message,
        "sql": sql,
        "sql_explanation": None,
        "results": None,
        "answer": None,
        "visualization": None,
        "conversation_id": conversation_id
    }


def _success_response(
    message,
    conversation_id,
    answer,
    sql=None,
    sql_explanation=None,
    results=None,
    visualization=None
):
    return {
        "success": True,
        "message": message,
        "sql": sql,
        "sql_explanation": sql_explanation,
        "results": results,
        "answer": answer,
        "visualization": visualization,
        "conversation_id": conversation_id
    }


# ============================================================
# 4. MYSQL ERROR HELPERS
# ============================================================

def _get_mysql_error_number(error):
    """
    Safely inspect an exception and its chained causes
    to identify the underlying MySQL error number.

    SQLAlchemy commonly wraps the original MySQL connector
    exception inside its .orig attribute.
    """

    pending_errors = [error]
    visited = set()

    while pending_errors:

        current_error = pending_errors.pop(0)

        if current_error is None or id(current_error) in visited:
            continue

        visited.add(id(current_error))

        original_error = getattr(current_error, "orig", None)

        if original_error is not None:

            error_number = getattr(original_error, "errno", None)

            if isinstance(error_number, int):
                return error_number

            original_args = getattr(original_error, "args", ())

            if (
                isinstance(original_args, tuple)
                and original_args
                and isinstance(original_args[0], int)
            ):
                return original_args[0]

            pending_errors.append(original_error)

        error_number = getattr(current_error, "errno", None)

        if isinstance(error_number, int):
            return error_number

        current_args = getattr(current_error, "args", ())

        if (
            isinstance(current_args, tuple)
            and current_args
            and isinstance(current_args[0], int)
        ):
            return current_args[0]

        pending_errors.append(
            getattr(current_error, "__cause__", None)
        )

        pending_errors.append(
            getattr(current_error, "__context__", None)
        )

    return None


def _is_group_by_error(error):
    """
    Return True only for MySQL Error 1055.

    This error is associated with ONLY_FULL_GROUP_BY
    incompatibilities.
    """

    return _get_mysql_error_number(error) == 1055


# ============================================================
# 5. CONVERSATIONAL MESSAGE HANDLING
# ============================================================

def _is_conversational_message(user_question):
    """
    Identify clear basic conversational messages that do not require SQL.
    """

    question = " ".join(
        user_question.lower().strip().split()
    )

    patterns = [
        # Greetings
        r"^(hi|hello|hey|hiya)[!. ]*$",
        r"^good morning[!. ]*$",
        r"^good afternoon[!. ]*$",
        r"^good evening[!. ]*$",

        # Small talk
        r"^how are you[?!. ]*$",
        r"^how are you doing[?!. ]*$",
        r"^how is it going[?!. ]*$",

        # Gratitude
        r"^(thanks|thank you|thanks a lot|thank you so much)[!. ]*$",

        # Goodbye
        r"^(bye|goodbye|see you|see you later|take care)[!. ]*$",

        # Identity
        r"^who are you[?!. ]*$",
        r"^what are you[?!. ]*$",

        # Capabilities
        r"^what can you do[?!. ]*$",
        r"^what are your capabilities[?!. ]*$",
        r"^how can you help me[?!. ]*$",

        # Usage help
        r"^how do i upload (a |my )?dataset[?!. ]*$",
        r"^how do i upload (a |my )?file[?!. ]*$",
        r"^how do i use (this|the) (app|application|platform)[?!. ]*$",
        r"^how do i use the ai data analyst[?!. ]*$",
        r"^help[!. ]*$"
    ]

    return any(
        re.fullmatch(pattern, question)
        for pattern in patterns
    )


def _handle_conversational_message(
    conversation_id,
    user_id,
    dataset_id,
    user_question
):
    """
    Generate and save a conversational reply without SQL generation.
    """

    try:

        answer = generate_conversational_response(user_question)

        if not isinstance(answer, str) or not answer.strip():
            raise ValueError(
                "The AI returned an empty conversational response."
            )

        answer = answer.strip()

        _save_assistant_message(
            conversation_id=conversation_id,
            user_id=user_id,
            dataset_id=dataset_id,
            content=answer
        )

        return _success_response(
            message="Conversational response generated successfully.",
            conversation_id=conversation_id,
            answer=answer
        )

    except Exception:

        logger.exception(
            "Conversational response generation failed."
        )

        message = (
            "I'm having trouble responding right now. "
            "Please try again."
        )

        _save_assistant_message(
            conversation_id=conversation_id,
            user_id=user_id,
            dataset_id=dataset_id,
            content=message
        )

        return _failure_response(message, conversation_id)


# ============================================================
# 6. DATASET METADATA QUESTION HANDLING
# ============================================================

def _normalize_metadata_question(user_question):
    """
    Normalize a metadata question for deterministic matching.
    """

    question = user_question.lower().strip()

    question = re.sub(r"\s+", " ", question)

    return question


def _get_metadata_question_type(user_question):
    """
    Identify supported dataset metadata questions.

    These questions can be answered directly from the retrieved
    schema and do not require SQL generation or an LLM request.

    Returns:
        str or None
    """

    question = _normalize_metadata_question(user_question)

    # --------------------------------------------------------
    # Dataset name
    # --------------------------------------------------------

    dataset_name_patterns = [
        r"^(what is|what's|tell me) (the )?(name of )?(my |this |the )?dataset[?!. ]*$",

        r"^(show|display) (me )?(the )?(name of )?(my |this |the )?dataset[?!. ]*$",

        r"^what dataset am i using[?!. ]*$",

        r"^which dataset am i using[?!. ]*$"
    ]

    if any(
        re.fullmatch(pattern, question)
        for pattern in dataset_name_patterns
    ):
        return "dataset_name"

    # --------------------------------------------------------
    # Combined row and column count
    # --------------------------------------------------------

    combined_count_patterns = [
        r"^how many rows and columns (are there|does (my |this |the )?dataset have|are available|does it have)[?!. ]*$",

        r"^(show|tell me) (the )?(total )?(number|count) of rows and columns[?!. ]*$",

        r"^what is the (total )?(number|count) of rows and columns[?!. ]*$",

        r"^give me (the )?(total )?(number|count) of rows and columns[?!. ]*$"
    ]

    if any(
        re.fullmatch(pattern, question)
        for pattern in combined_count_patterns
    ):
        return "row_column_count"

    # --------------------------------------------------------
    # Row count
    # --------------------------------------------------------

    row_count_patterns = [
        r"^how many rows (are there|does (my |this |the )?dataset have|are available|does it have)[?!. ]*$",

        r"^how many records (are there|does (my |this |the )?dataset have|are available|does it have)[?!. ]*$",

        r"^(show|tell me) (the )?(total )?(number|count) of rows[?!. ]*$",

        r"^what is the (total )?(number|count) of rows[?!. ]*$",

        r"^how many rows are in (my |this |the )?dataset[?!. ]*$",

        r"^how many records are in (my |this |the )?dataset[?!. ]*$"
    ]

    if any(
        re.fullmatch(pattern, question)
        for pattern in row_count_patterns
    ):
        return "row_count"

    # --------------------------------------------------------
    # Column count
    # --------------------------------------------------------

    column_count_patterns = [
        r"^how many columns (are there|does (my |this |the )?dataset have|are available|does it have)[?!. ]*$",

        r"^(show|tell me) (the )?(total )?(number|count) of columns[?!. ]*$",

        r"^what is the (total )?(number|count) of columns[?!. ]*$",

        r"^how many columns are in (my |this |the )?dataset[?!. ]*$"
    ]

    if any(
        re.fullmatch(pattern, question)
        for pattern in column_count_patterns
    ):
        return "column_count"

    # --------------------------------------------------------
    # Available column names
    # --------------------------------------------------------

    column_list_patterns = [
        r"^(which|what) columns are available( in (my |this |the )?dataset)?[?!. ]*$",

        r"^(which|what) columns (does|do) (my |this |the )?dataset (have|contain)[?!. ]*$",

        r"^(list|show|display) (me )?(all )?(the )?(available )?columns( in (my |this |the )?dataset)?[?!. ]*$",

        r"^(give me|tell me) (all )?(the )?(available )?columns( in (my |this |the )?dataset)?[?!. ]*$",

        r"^what are the columns (in|of) (my |this |the )?dataset[?!. ]*$",

        r"^which columns do i have[?!. ]*$"
    ]

    if any(
        re.fullmatch(pattern, question)
        for pattern in column_list_patterns
    ):
        return "column_list"

    return None


def _get_metadata_answer(schema, metadata_type):
    """
    Build a deterministic answer using trusted dataset schema metadata.

    No LLM request or SQL execution is required.
    """

    if not isinstance(schema, dict):
        raise ValueError("Dataset schema is unavailable.")

    dataset_name = schema.get("dataset_name")
    total_rows = schema.get("total_rows")
    total_columns = schema.get("total_columns")
    columns = schema.get("columns")

    if metadata_type == "dataset_name":

        if not isinstance(dataset_name, str) or not dataset_name.strip():
            raise ValueError("Dataset name is unavailable.")

        return (
            f"The name of your dataset is **{dataset_name}**."
        )

    if metadata_type == "row_count":

        if (
            isinstance(total_rows, bool)
            or not isinstance(total_rows, int)
            or total_rows < 0
        ):
            raise ValueError("Dataset row count is unavailable.")

        return (
            f"Your dataset contains **{total_rows:,} rows**."
        )

    if metadata_type == "column_count":

        if (
            isinstance(total_columns, bool)
            or not isinstance(total_columns, int)
            or total_columns < 0
        ):
            raise ValueError("Dataset column count is unavailable.")

        return (
            f"Your dataset contains **{total_columns:,} columns**."
        )

    if metadata_type == "row_column_count":

        if (
            isinstance(total_rows, bool)
            or not isinstance(total_rows, int)
            or total_rows < 0
        ):
            raise ValueError("Dataset row count is unavailable.")

        if (
            isinstance(total_columns, bool)
            or not isinstance(total_columns, int)
            or total_columns < 0
        ):
            raise ValueError("Dataset column count is unavailable.")

        return (
            f"Your dataset contains **{total_rows:,} rows** "
            f"and **{total_columns:,} columns**."
        )

    if metadata_type == "column_list":

        allowed_columns = _get_allowed_column_names(schema)

        column_lines = "\n".join(
            f"{index}. `{column_name}`"
            for index, column_name in enumerate(
                allowed_columns,
                start=1
            )
        )

        return (
            f"Your dataset contains **{len(allowed_columns)} columns**:\n\n"
            f"{column_lines}"
        )

    raise ValueError("Unsupported dataset metadata question.")


def _handle_metadata_question(
    conversation_id,
    user_id,
    dataset_id,
    user_question,
    schema
):
    """
    Handle supported dataset metadata questions directly.

    This avoids unnecessary SQL generation and Groq API requests.
    """

    metadata_type = _get_metadata_question_type(user_question)

    if metadata_type is None:
        return None

    try:

        answer = _get_metadata_answer(
            schema=schema,
            metadata_type=metadata_type
        )

        _save_assistant_message(
            conversation_id=conversation_id,
            user_id=user_id,
            dataset_id=dataset_id,
            content=answer
        )

        return _success_response(
            message="Dataset metadata retrieved successfully.",
            conversation_id=conversation_id,
            answer=answer
        )

    except Exception:

        logger.exception(
            "Dataset metadata response generation failed."
        )

        message = (
            "I couldn't retrieve the requested dataset information. "
            "Please try again."
        )

        _save_assistant_message(
            conversation_id=conversation_id,
            user_id=user_id,
            dataset_id=dataset_id,
            content=message
        )

        return _failure_response(message, conversation_id)


# ============================================================
# 7. PREVIOUS QUERY VISUALIZATION
# ============================================================

def _is_visualization_request(user_question):
    """
    Identify requests that explicitly ask to visualize previous results.
    """

    question = " ".join(
        str(user_question or "").lower().strip().split()
    )

    previous_result_patterns = [
        r"\bprevious\s+(query\s+)?results?\b",
        r"\bprevious\s+(query|analysis)\b",
        r"\blast\s+(query|results?|analysis)\b",
        r"\bprior\s+(query|results?|analysis)\b",
        r"\bearlier\s+(query|results?|analysis)\b",
        r"\bfrom\s+the\s+previous\s+results?\b",
        r"\bfrom\s+my\s+previous\s+results?\b",
        r"\bfrom\s+the\s+last\s+query\b",
        r"\busing\s+the\s+previous\s+results?\b",
        r"\busing\s+the\s+last\s+query\b",
        r"\bvisuali[sz]e\s+(the\s+)?(previous|last|prior)\s+results?\b",
        r"\bmake\s+a\s+chart\s+from\s+(the\s+)?(previous|last)\s+results?\b",
        r"\bcreate\s+a\s+chart\s+from\s+(the\s+)?(previous|last)\s+results?\b",
        r"\bturn\s+(the\s+)?(previous|last)\s+results?\s+into\s+a\s+chart\b"
    ]

    return any(
        re.search(pattern, question)
        for pattern in previous_result_patterns
    )


def _get_previous_successful_sql(history):
    """
    Find the most recent SQL saved with an assistant message.
    """

    for message in reversed(history):

        if message.get("role") != "assistant":
            continue

        previous_sql = message.get("generated_sql")

        if isinstance(previous_sql, str) and previous_sql.strip():
            return previous_sql.strip()

    return None


def _execute_previous_query(
    previous_sql,
    schema,
    dataset_id,
    user_id
):
    """
    Revalidate and re-execute a previous successful query.
    """

    validated_query = validate_sql(
        sql_query=previous_sql,
        allowed_table=schema["table_name"],
        allowed_columns=_get_allowed_column_names(schema)
    )

    query_result = execute_query(
        validated_query=validated_query,
        dataset_id=dataset_id,
        user_id=user_id
    )

    formatted_result = format_query_results(query_result)

    return validated_query, formatted_result


def _handle_visualization_request(
    conversation_id,
    user_id,
    dataset_id,
    user_question,
    history,
    schema
):
    """
    Create a chart from the most recent successful query.
    """

    previous_sql = _get_previous_successful_sql(history)

    if not previous_sql:

        message = (
            "I couldn't find a previous successful query to visualize. "
            "Please ask a data question first, then request a chart."
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message
        )

        return _failure_response(message, conversation_id)

    try:

        validated_query, formatted_result = _execute_previous_query(
            previous_sql=previous_sql,
            schema=schema,
            dataset_id=dataset_id,
            user_id=user_id
        )

    except (ValueError, RuntimeError) as error:

        logger.warning(
            "Previous query could not be reused: %s",
            error
        )

        message = (
            "I couldn't reuse the previous query to create the chart. "
            "Please run your data question again."
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message
        )

        return _failure_response(message, conversation_id)

    except Exception:

        logger.exception(
            "Unexpected error while reusing previous query."
        )

        message = (
            "An unexpected error occurred while preparing the chart. "
            "Please try your data question again."
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message
        )

        return _failure_response(message, conversation_id)

    # Prepare visualization.
    try:

        visualization = prepare_visualization(
            formatted_result,
            user_question
        )

    except Exception:

        logger.exception("Visualization preparation failed.")

        visualization = None

    if visualization is None:

        message = (
            "I found your previous query results, but couldn't create "
            "a suitable chart from them. Try requesting a different "
            "chart type or asking for results grouped by a category."
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message,
            generated_sql=validated_query["sql"],
            query_results=formatted_result
        )

        return {
            "success": False,
            "message": message,
            "sql": validated_query["sql"],
            "sql_explanation": None,
            "results": formatted_result,
            "answer": None,
            "visualization": None,
            "conversation_id": conversation_id
        }

    answer = (
        "Here is the chart based on your previous query results."
    )

    _save_assistant_message(
        conversation_id,
        user_id,
        dataset_id,
        answer,
        generated_sql=validated_query["sql"],
        query_results=formatted_result,
        visualization_metadata=_get_visualization_metadata(
            visualization
        )
    )

    return _success_response(
        message="Chart created successfully.",
        conversation_id=conversation_id,
        answer=answer,
        sql=validated_query["sql"],
        results=formatted_result,
        visualization=visualization
    )


# ============================================================
# 8. SQL VALIDATION AND EXECUTION
# ============================================================

def _execute_generated_sql(
    schema,
    sql_result,
    user_question,
    conversation_history,
    dataset_id,
    user_id
):
    """
    Validate and execute generated SQL.

    If the database returns MySQL Error 1055, request one
    corrected SQL query, validate it, and retry execution once.
    """

    sql_query = sql_result.get("sql")
    sql_explanation = sql_result.get("explanation")

    # 1. Validate original generated SQL.
    validated_query = validate_sql(
        sql_query=sql_query,
        allowed_table=schema["table_name"],
        allowed_columns=_get_allowed_column_names(schema)
    )

    try:

        # 2. First execution attempt.
        query_result = execute_query(
            validated_query=validated_query,
            dataset_id=dataset_id,
            user_id=user_id
        )

        return validated_query, query_result, sql_explanation

    except RuntimeError as execution_error:

        # 3. Only correct MySQL Error 1055.
        if not _is_group_by_error(execution_error):
            raise

        logger.warning(
            "MySQL Error 1055 detected. Attempting one SQL correction."
        )

    # 4. Request corrected SQL.
    corrected_result = correct_sql(
        schema=schema,
        user_question=user_question,
        failed_sql=validated_query["sql"],
        error_description=(
            "MySQL Error 1055: ONLY_FULL_GROUP_BY violation. "
            "One or more selected expressions are incompatible "
            "with the GROUP BY clause. Correct the aggregation "
            "or window-function expressions while preserving "
            "the original requested analysis."
        ),
        conversation_history=conversation_history
    )

    corrected_sql_query = corrected_result.get("sql")
    corrected_explanation = corrected_result.get("explanation")

    if not corrected_sql_query:

        raise RuntimeError(
            "The AI could not correct the SQL query after "
            "the database reported a GROUP BY compatibility error."
        )

    # 5. Validate corrected SQL before execution.
    corrected_validated_query = validate_sql(
        sql_query=corrected_sql_query,
        allowed_table=schema["table_name"],
        allowed_columns=_get_allowed_column_names(schema)
    )

    # 6. Retry execution exactly once.
    corrected_query_result = execute_query(
        validated_query=corrected_validated_query,
        dataset_id=dataset_id,
        user_id=user_id
    )

    logger.info(
        "SQL correction succeeded after MySQL Error 1055."
    )

    return (
        corrected_validated_query,
        corrected_query_result,
        corrected_explanation or sql_explanation
    )


# ============================================================
# 9. MAIN DATA ANALYST FUNCTION
# ============================================================

def analyze_dataset_question(
    dataset_id,
    user_id,
    user_question,
    conversation_id=None
):
    """
    Analyze a user's question about a selected dataset.

    Handles:
    - Basic conversational interactions
    - Direct dataset metadata questions
    - SQL generation
    - SQL validation
    - SQL execution
    - One controlled SQL correction for MySQL Error 1055
    - Result formatting
    - AI response generation
    - Visualization
    - Conversation persistence
    """

    # --------------------------------------------------------
    # 1. Validate user question
    # --------------------------------------------------------

    if not isinstance(user_question, str) or not user_question.strip():
        raise ValueError("User question cannot be empty.")

    user_question = user_question.strip()

    # --------------------------------------------------------
    # 2. Retrieve dataset schema and verify ownership
    # --------------------------------------------------------

    schema = get_dataset_schema(dataset_id, user_id)

    # --------------------------------------------------------
    # 3. Create conversation if necessary
    # --------------------------------------------------------

    if conversation_id is None:

        conversation_id = create_conversation(
            user_id=user_id,
            dataset_id=dataset_id,
            conversation_title=generate_conversation_title(
                user_question
            )
        )

    # --------------------------------------------------------
    # 4. Retrieve conversation history before saving new question
    # --------------------------------------------------------

    history = get_conversation_history(
        conversation_id=conversation_id,
        user_id=user_id,
        dataset_id=dataset_id
    )

    # --------------------------------------------------------
    # 5. Save user question
    # --------------------------------------------------------

    add_message(
        conversation_id=conversation_id,
        user_id=user_id,
        dataset_id=dataset_id,
        role="user",
        content=user_question
    )

    # --------------------------------------------------------
    # 6. Handle basic conversational messages
    # --------------------------------------------------------

    if _is_conversational_message(user_question):

        return _handle_conversational_message(
            conversation_id=conversation_id,
            user_id=user_id,
            dataset_id=dataset_id,
            user_question=user_question
        )

    # --------------------------------------------------------
    # 7. Handle dataset metadata questions directly
    #
    # No SQL generation.
    # No Groq API request.
    # No database query.
    # --------------------------------------------------------

    metadata_response = _handle_metadata_question(
        conversation_id=conversation_id,
        user_id=user_id,
        dataset_id=dataset_id,
        user_question=user_question,
        schema=schema
    )

    if metadata_response is not None:
        return metadata_response

    # --------------------------------------------------------
    # 8. Handle visualization requests for previous results
    # --------------------------------------------------------

    if _is_visualization_request(user_question):

        return _handle_visualization_request(
            conversation_id=conversation_id,
            user_id=user_id,
            dataset_id=dataset_id,
            user_question=user_question,
            history=history,
            schema=schema
        )

    # --------------------------------------------------------
    # 9. Generate SQL for normal data questions and new charts
    # --------------------------------------------------------

    try:

        sql_result = generate_sql(
            schema,
            user_question,
            conversation_history=history
        )

        if not isinstance(sql_result, dict):
            raise ValueError(
                "The SQL generator returned an invalid response."
            )

        sql_query = sql_result.get("sql")
        sql_explanation = sql_result.get("explanation")

    except (ValueError, RuntimeError) as error:

        logger.warning(
            "SQL generation failed: %s",
            error
        )

        message = str(error)

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message
        )

        return _failure_response(message, conversation_id)

    except Exception:

        logger.exception(
            "Unexpected SQL generation failure."
        )

        message = (
            "An unexpected error occurred while generating SQL."
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message
        )

        return _failure_response(message, conversation_id)

    # --------------------------------------------------------
    # 10. Handle questions for which SQL could not be generated
    # --------------------------------------------------------

    if not sql_query:

        failure_message = (
            sql_explanation
            or "Unable to generate a SQL query. Please rephrase your question."
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            failure_message
        )

        return _failure_response(
            failure_message,
            conversation_id
        )

    # --------------------------------------------------------
    # 11. Validate and execute SQL
    # --------------------------------------------------------

    try:

        (
            validated_query,
            query_result,
            sql_explanation
        ) = _execute_generated_sql(
            schema=schema,
            sql_result=sql_result,
            user_question=user_question,
            conversation_history=history,
            dataset_id=dataset_id,
            user_id=user_id
        )

    except (ValueError, RuntimeError) as error:

        logger.warning(
            "SQL validation or execution failed: %s",
            error
        )

        message = (
            "The query could not be executed successfully. "
            "Please review your question or try rephrasing it."
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message
        )

        return _failure_response(
            message,
            conversation_id,
            sql_query
        )

    except Exception:

        logger.exception(
            "Unexpected SQL validation or execution failure."
        )

        message = (
            "An unexpected error occurred while executing the query."
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message
        )

        return _failure_response(
            message,
            conversation_id,
            sql_query
        )

    # --------------------------------------------------------
    # 12. Format query results
    # --------------------------------------------------------

    try:

        formatted_result = format_query_results(
            query_result
        )

        ai_friendly_results = format_results_for_ai(
            formatted_result
        )

    except Exception:

        logger.exception(
            "Query result formatting failed."
        )

        message = (
            "The query succeeded, but its results could not be formatted."
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message
        )

        return _failure_response(
            message,
            conversation_id,
            validated_query["sql"]
        )

    # --------------------------------------------------------
    # 13. Prepare visualization
    # --------------------------------------------------------

    visualization = None

    try:

        visualization = prepare_visualization(
            formatted_result,
            user_question
        )

    except Exception:

        logger.exception(
            "Visualization preparation failed."
        )

    visualization_metadata = _get_visualization_metadata(
        visualization
    )

    # --------------------------------------------------------
    # 14. Generate natural-language answer
    # --------------------------------------------------------

    try:

        ai_answer = generate_response(
            user_question,
            sql_explanation,
            ai_friendly_results
        )

        if not isinstance(ai_answer, str) or not ai_answer.strip():
            raise ValueError(
                "The AI returned an empty explanation."
            )

        ai_answer = ai_answer.strip()

    except Exception:

        logger.exception(
            "AI response generation failed."
        )

        message = (
            "The data query succeeded, but the AI could not generate "
            "an explanation. You can still view the query results below."
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message,
            generated_sql=validated_query["sql"],
            query_results=formatted_result,
            visualization_metadata=visualization_metadata
        )

        return {
            "success": True,
            "message": message,
            "sql": validated_query["sql"],
            "sql_explanation": sql_explanation,
            "results": formatted_result,
            "answer": None,
            "visualization": visualization,
            "conversation_id": conversation_id
        }

    # --------------------------------------------------------
    # 15. Save assistant response and query information
    # --------------------------------------------------------

    _save_assistant_message(
        conversation_id=conversation_id,
        user_id=user_id,
        dataset_id=dataset_id,
        content=ai_answer,
        generated_sql=validated_query["sql"],
        query_results=formatted_result,
        visualization_metadata=visualization_metadata
    )

    # --------------------------------------------------------
    # 16. Return complete response
    # --------------------------------------------------------

    return _success_response(
        message="Analysis completed successfully.",
        conversation_id=conversation_id,
        answer=ai_answer,
        sql=validated_query["sql"],
        sql_explanation=sql_explanation,
        results=formatted_result,
        visualization=visualization
    )
