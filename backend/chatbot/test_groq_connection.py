
from backend.chatbot.llm_client import (
    test_groq_connection as check_groq_connection
)


if __name__ == "__main__":
    try:
        answer = check_groq_connection()

        print("Groq connection successful!")
        print("AI Response:", answer)

    except Exception as error:
        print("Groq connection failed.")
        print("Error:", error)
