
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


def analyze_dataset_question(
    dataset_id,
    user_id,
    user_question,
    conversation_id=None
):
    """
    Analyze a user's question about a selected dataset.

    Supports follow-up questions using conversation history.
    Stores conversations and messages in MySQL.
    """

    # Step 1: Validate user question
    if not isinstance(user_question, str) or not user_question.strip():
        raise ValueError("User question cannot be empty.")

    user_question = user_question.strip()

    # Step 2: Retrieve dataset schema and verify ownership
    schema = get_dataset_schema(dataset_id, user_id)

    # Step 3: Create a conversation if no ID was provided
    if conversation_id is None:
        conversation_id = create_conversation(
            user_id=user_id,
            dataset_id=dataset_id
        )

    # Step 4: Retrieve previous conversation history
    history = get_conversation_history(
        conversation_id=conversation_id,
        user_id=user_id
    )

    # Step 5: Store the current user's question
    add_message(
        conversation_id=conversation_id,
        user_id=user_id,
        role="user",
        content=user_question
    )

    # Step 6: Generate SQL using previous conversation history
    sql_result = generate_sql(
        schema,
        user_question,
        conversation_history=history
    )

    sql_query = sql_result.get("sql")
    sql_explanation = sql_result.get("explanation")

    # Step 7: Handle SQL generation failure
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

    # Step 8: Validate SQL
    validated_query = validate_sql(
        sql_query,
        schema["table_name"]
    )

    # Step 9: Execute SQL
    query_result = execute_query(validated_query)

    # Step 10: Format query results
    formatted_result = format_query_results(query_result)

    ai_friendly_results = format_results_for_ai(
        formatted_result
    )

    # Step 11: Generate natural-language explanation
    ai_answer = generate_response(
        user_question,
        sql_explanation,
        ai_friendly_results
    )

    # Step 12: Store AI response and generated SQL
    add_message(
        conversation_id=conversation_id,
        user_id=user_id,
        role="assistant",
        content=ai_answer,
        generated_sql=validated_query["sql"]
    )

    # Step 13: Return complete response
    return {
        "success": True,
        "message": "Analysis completed successfully.",
        "sql": validated_query["sql"],
        "sql_explanation": sql_explanation,
        "results": formatted_result,
        "answer": ai_answer,
        "conversation_id": conversation_id
    }
