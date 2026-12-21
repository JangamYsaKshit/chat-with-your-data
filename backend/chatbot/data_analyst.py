import logging
import re

from backend.chatbot.schema_retriever import get_dataset_schema
from backend.chatbot.sql_generator import generate_sql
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

        return {
            "success": True,
            "message": "Conversational response generated successfully.",
            "sql": None,
            "sql_explanation": None,
            "results": None,
            "answer": answer,
            "visualization": None,
            "conversation_id": conversation_id
        }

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


def _is_visualization_request(user_question):
    """
    Identify requests that explicitly ask to visualize previous results.

    New chart questions such as:
        "Create a bar chart showing total sales by product"

    must generate a new SQL query.

    Only requests referring to previous or last query results should
    reuse previously generated SQL.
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
        previous_sql,
        schema["table_name"]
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

    # Save the chart response, query results, and chart metadata.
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

    return {
        "success": True,
        "message": "Chart created successfully.",
        "sql": validated_query["sql"],
        "sql_explanation": None,
        "results": formatted_result,
        "answer": answer,
        "visualization": visualization,
        "conversation_id": conversation_id
    }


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
    - SQL generation
    - SQL validation
    - SQL execution
    - Result formatting
    - AI response generation
    - Visualization
    - Conversation persistence
    """

    # 1. Validate user question.
    if not isinstance(user_question, str) or not user_question.strip():
        raise ValueError("User question cannot be empty.")

    user_question = user_question.strip()

    # 2. Retrieve dataset schema and verify ownership.
    schema = get_dataset_schema(dataset_id, user_id)

    # 3. Create conversation if necessary.
    if conversation_id is None:

        conversation_id = create_conversation(
            user_id=user_id,
            dataset_id=dataset_id,
            conversation_title=generate_conversation_title(
                user_question
            )
        )

    # 4. Retrieve conversation history before saving new question.
    history = get_conversation_history(
        conversation_id=conversation_id,
        user_id=user_id,
        dataset_id=dataset_id
    )

    # 5. Save user question.
    add_message(
        conversation_id=conversation_id,
        user_id=user_id,
        dataset_id=dataset_id,
        role="user",
        content=user_question
    )

    # 6. Handle basic conversational messages without SQL.
    if _is_conversational_message(user_question):

        return _handle_conversational_message(
            conversation_id=conversation_id,
            user_id=user_id,
            dataset_id=dataset_id,
            user_question=user_question
        )

    # 7. Reuse previous SQL only when the user explicitly refers
    #    to previous or last query results.
    if _is_visualization_request(user_question):

        return _handle_visualization_request(
            conversation_id=conversation_id,
            user_id=user_id,
            dataset_id=dataset_id,
            user_question=user_question,
            history=history,
            schema=schema
        )

    # 8. Generate SQL for normal data questions and new chart questions.
    try:

        sql_result = generate_sql(
            schema,
            user_question,
            conversation_history=history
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

    # 9. Handle questions for which SQL could not be generated.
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

    # 10. Validate SQL.
    try:

        validated_query = validate_sql(
            sql_query,
            schema["table_name"]
        )

    except ValueError as error:

        logger.warning(
            "Generated SQL rejected: %s",
            error
        )

        message = (
            f"The generated SQL query was rejected: {error}"
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message
        )

        return _failure_response(
            message,
            conversation_id
        )

    # 11. Execute SQL with independent ownership verification.
    try:

        query_result = execute_query(
            validated_query=validated_query,
            dataset_id=dataset_id,
            user_id=user_id
        )

    except (ValueError, RuntimeError) as error:

        logger.warning(
            "Query execution failed: %s",
            error
        )

        message = str(error)

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message,
            generated_sql=validated_query["sql"]
        )

        return _failure_response(
            message,
            conversation_id,
            validated_query["sql"]
        )

    except Exception:

        logger.exception(
            "Unexpected query execution failure."
        )

        message = (
            "An unexpected error occurred while executing the query."
        )

        _save_assistant_message(
            conversation_id,
            user_id,
            dataset_id,
            message,
            generated_sql=validated_query["sql"]
        )

        return _failure_response(
            message,
            conversation_id,
            validated_query["sql"]
        )

    # 12. Format query results.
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
            message,
            generated_sql=validated_query["sql"]
        )

        return _failure_response(
            message,
            conversation_id,
            validated_query["sql"]
        )

    # 13. Prepare visualization for the newly generated query.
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

    # Extract chart metadata for conversation persistence.
    visualization_metadata = _get_visualization_metadata(
        visualization
    )

    # 14. Generate natural-language answer.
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

    # 15. Save assistant response, SQL, query results,
    #     and visualization metadata.
    add_message(
        conversation_id=conversation_id,
        user_id=user_id,
        dataset_id=dataset_id,
        role="assistant",
        content=ai_answer,
        generated_sql=validated_query["sql"],
        query_results=formatted_result,
        visualization_metadata=visualization_metadata
    )

    # 16. Return complete response.
    return {
        "success": True,
        "message": "Analysis completed successfully.",
        "sql": validated_query["sql"],
        "sql_explanation": sql_explanation,
        "results": formatted_result,
        "answer": ai_answer,
        "visualization": visualization,
        "conversation_id": conversation_id
    }
