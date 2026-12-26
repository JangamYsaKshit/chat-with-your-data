
from backend.chatbot.schema_retriever import get_dataset_schema
from backend.chatbot.sql_generator import generate_sql


DATASET_ID = 16
USER_ID = 2

try:
    # Retrieve dataset schema
    schema = get_dataset_schema(DATASET_ID, USER_ID)

    # Ask a natural-language question
    user_question = "How many customers are there in each country?"

    # Generate SQL
    result = generate_sql(schema, user_question)

    print("\nGenerated SQL:")
    print(result["sql"])

    print("\nExplanation:")
    print(result["explanation"])

except Exception as error:
    print("SQL generation failed:", error)
