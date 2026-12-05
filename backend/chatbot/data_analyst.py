
from backend.chatbot.schema_retriever import get_dataset_schema
from backend.chatbot.sql_generator import generate_sql
from backend.chatbot.sql_validator import validate_sql
from backend.chatbot.query_executor import execute_query

from backend.chatbot.result_formatter import (
    format_query_results,
    format_results_for_ai
)

from backend.chatbot.response_generator import generate_response

from backend.chatbot.conversation_manager import (
    create_conversation,
    add_message,
    get_conversation_history
)


# =========================================================
# 1. GENERATE CONVERSATION TITLE
# =========================================================

def generate_conversation_title(user_question, max_length=50):
    """
    Create a conversation title from the user's first question.

    Limits the title to max_length characters.
    """

    title = user_question.strip()

    if len(title) > max_length:
        title = title[:max_length - 3].rstrip() + "..."

    return title


# =========================================================
# 2. ANALYZE DATASET QUESTION
# =========================================================

def analyze_dataset_question(
    dataset_id,
    user_id,
    user_question,
    conversation_id=None
):
    """
    Analyze a user's question about a selected dataset.

    Features:
    - Generates SQL from natural-language questions.
    - Supports follow-up questions using conversation history.
    - Automatically generates conversation titles.
    - Stores conversations and messages in MySQL.
    - Validates and executes generated SQL.
    - Generates natural-language answers.
    """

    # -----------------------------------------------------
    # STEP 1: VALIDATE USER QUESTION
    # -----------------------------------------------------

    if not isinstance(user_question, str) or not user_question.strip():
        raise ValueError("User question cannot be empty.")

    user_question = user_question.strip()

    # -----------------------------------------------------
    # STEP 2: RETRIEVE DATASET SCHEMA
    # -----------------------------------------------------

    schema = get_dataset_schema(
        dataset_id,
        user_id
    )

    # -----------------------------------------------------
    # STEP 3: CREATE A NEW CONVERSATION IF REQUIRED
    # -----------------------------------------------------

    if conversation_id is None:

        conversation_title = generate_conversation_title(
            user_question
        )

        conversation_id = create_conversation(
            user_id=user_id,
            dataset_id=dataset_id,
            conversation_title=conversation_title
        )

    # -----------------------------------------------------
    # STEP 4: RETRIEVE PREVIOUS CONVERSATION HISTORY
    # -----------------------------------------------------

    history = get_conversation_history(
        conversation_id=conversation_id,
        user_id=user_id
    )

    # -----------------------------------------------------
    # STEP 5: SAVE USER QUESTION
    # -----------------------------------------------------

    add_message(
        conversation_id=conversation_id,
        user_id=user_id,
        role="user",
        content=user_question
    )

    # -----------------------------------------------------
    # STEP 6: GENERATE SQL
    # -----------------------------------------------------

    sql_result = generate_sql(
        schema,
        user_question,
        conversation_history=history
    )

    sql_query = sql_result.get("sql")
    sql_explanation = sql_result.get("explanation")

    # -----------------------------------------------------
    # STEP 7: HANDLE SQL GENERATION FAILURE
    # -----------------------------------------------------

    if not sql_query:

        failure_message = (
            sql_explanation or "Unable to generate SQL."
        )

        add_message(
            conversation_id=conversation_id,
            user_id=user_id,
            role="assistant",
            content=failure_message
        )

        return {
            "success": False,
            "message": failure_message,
            "sql": None,
            "results": None,
            "answer": None,
            "conversation_id": conversation_id
        }

    # -----------------------------------------------------
    # STEP 8: VALIDATE GENERATED SQL
    # -----------------------------------------------------

    validated_query = validate_sql(
        sql_query,
        schema["table_name"]
    )

    # -----------------------------------------------------
    # STEP 9: EXECUTE VALIDATED SQL
    # -----------------------------------------------------

    query_result = execute_query(
        validated_query
    )

    # -----------------------------------------------------
    # STEP 10: FORMAT QUERY RESULTS
    # -----------------------------------------------------

    formatted_result = format_query_results(
        query_result
    )

    ai_friendly_results = format_results_for_ai(
        formatted_result
    )

    # -----------------------------------------------------
    # STEP 11: GENERATE NATURAL-LANGUAGE ANSWER
    # -----------------------------------------------------

    ai_answer = generate_response(
        user_question,
        sql_explanation,
        ai_friendly_results
    )

    # -----------------------------------------------------
    # STEP 12: SAVE ASSISTANT RESPONSE
    # -----------------------------------------------------

    add_message(
        conversation_id=conversation_id,
        user_id=user_id,
        role="assistant",
        content=ai_answer,
        generated_sql=validated_query["sql"]
    )

    # -----------------------------------------------------
    # STEP 13: RETURN COMPLETE RESPONSE
    # -----------------------------------------------------

    return {
        "success": True,
        "message": "Analysis completed successfully.",
        "sql": validated_query["sql"],
        "sql_explanation": sql_explanation,
        "results": formatted_result,
        "answer": ai_answer,
        "conversation_id": conversation_id
    }
