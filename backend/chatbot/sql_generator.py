
import json

from backend.chatbot.llm_client import client
from backend.chatbot.prompt_builder import build_sql_prompt


MODEL_NAME = "openai/gpt-oss-120b"


def generate_sql(schema, user_question, conversation_history=None):
    """
    Generate a MySQL query using:
    - Dataset schema
    - Current user question
    - Previous conversation history
    """

    # 1. Build the prompt with conversation history
    messages = build_sql_prompt(
        schema,
        user_question,
        conversation_history=conversation_history
    )

    # 2. Send the prompt to Groq
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        temperature=0,
        max_completion_tokens=1000,
        response_format={"type": "json_object"}
    )

    # 3. Extract the AI response
    ai_response = response.choices[0].message.content

    if not ai_response:
        raise RuntimeError("Groq returned an empty response.")

    # 4. Parse the JSON response
    try:
        result = json.loads(ai_response)
    except json.JSONDecodeError as error:
        raise ValueError("Groq returned invalid JSON.") from error

    # 5. Validate the response structure
    if not isinstance(result, dict):
        raise ValueError("Invalid response structure from Groq.")

    if "sql" not in result or "explanation" not in result:
        raise ValueError("Groq response is missing required fields.")

    sql_query = result["sql"]
    explanation = result["explanation"]

    if sql_query is not None and not isinstance(sql_query, str):
        raise ValueError("Generated SQL must be a string or null.")

    if not isinstance(explanation, str):
        raise ValueError("SQL explanation must be a string.")

    # 6. Return structured result
    return {
        "sql": sql_query,
        "explanation": explanation
    }
