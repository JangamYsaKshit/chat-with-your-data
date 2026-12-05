
import json
import logging

from backend.chatbot.llm_client import client
from backend.chatbot.prompt_builder import build_sql_prompt


logger = logging.getLogger(__name__)

MODEL_NAME = "openai/gpt-oss-120b"


def generate_sql(schema, user_question, conversation_history=None):
    """
    Generate a MySQL query using the dataset schema,
    user question and conversation history.
    """

    if not isinstance(user_question, str) or not user_question.strip():
        raise ValueError("User question cannot be empty.")

    try:
        messages = build_sql_prompt(
            schema,
            user_question.strip(),
            conversation_history=conversation_history
        )

        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            temperature=0,
            max_completion_tokens=1000,
            response_format={"type": "json_object"}
        )

    except Exception as error:
        logger.exception("SQL generation API request failed.")
        raise RuntimeError(
            "The SQL generation service is currently unavailable. "
            "Please try again."
        ) from error

    try:
        ai_response = response.choices[0].message.content

        if not ai_response or not ai_response.strip():
            raise ValueError("The AI returned an empty response.")

        result = json.loads(ai_response)

    except (AttributeError, IndexError, TypeError, json.JSONDecodeError) as error:
        logger.exception("Invalid response received from SQL generation API.")
        raise ValueError(
            "The AI returned an invalid response. Please try again."
        ) from error

    if not isinstance(result, dict):
        raise ValueError("The AI returned an invalid response structure.")

    if "sql" not in result or "explanation" not in result:
        raise ValueError("The AI response is missing required fields.")

    sql_query = result["sql"]
    explanation = result["explanation"]

    if sql_query is not None and not isinstance(sql_query, str):
        raise ValueError("The generated SQL must be text or null.")

    if isinstance(sql_query, str):
        sql_query = sql_query.strip() or None

    if not isinstance(explanation, str):
        raise ValueError("The SQL explanation must be text.")

    return {
        "sql": sql_query,
        "explanation": explanation.strip()
    }
