
from backend.chatbot.schema_retriever import get_dataset_schema

from backend.chatbot.prompt_builder import build_sql_prompt


DATASET_ID = 5
USER_ID = 1

try:
    # Retrieve actual dataset schema
    schema = get_dataset_schema(DATASET_ID, USER_ID)

    # Example user question
    user_question = "What is the average monthly salary?"

    # Build AI prompt
    messages = build_sql_prompt(schema, user_question)

    print("\nSystem Prompt:")
    print(messages[0]["content"])

    print("\nUser Prompt:")
    print(messages[1]["content"])

    print("\nPrompt builder test successful!")

except Exception as error:
    print("Prompt builder test failed:", error)
