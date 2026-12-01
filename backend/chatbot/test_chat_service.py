
from backend.chatbot.chat_service import send_message


# Start a new conversation
conversation_id = None

try:
    # First question
    conversation_id, response = send_message(
        conversation_id,
        "Hello! My name is Alex."
    )

    print("\nAI:", response)

    # Follow-up question
    conversation_id, response = send_message(
        conversation_id,
        "What is my name?"
    )

    print("\nAI:", response)

except Exception as error:
    print("Chat service test failed:", error)
