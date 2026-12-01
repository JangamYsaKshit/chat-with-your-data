
from backend.chatbot.schema_retriever import (
    get_dataset_schema,
    format_schema_for_prompt
)


# Use an existing dataset ID and your development user ID
DATASET_ID = 5
USER_ID = 1


try:
    # Retrieve dataset schema
    schema = get_dataset_schema(DATASET_ID, USER_ID)

    print("\nDataset Schema:")
    print(schema)

    # Convert schema into prompt-friendly text
    formatted_schema = format_schema_for_prompt(schema)

    print("\nFormatted Schema:")
    print(formatted_schema)

except Exception as error:
    print("Schema retrieval failed:", error)
