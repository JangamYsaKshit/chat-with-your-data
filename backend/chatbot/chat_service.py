
from backend.chatbot.conversation_manager import (
    create_conversation,
    add_message,
    get_conversation_history
)

from backend.chatbot.llm_client import client


# Groq model
MODEL_NAME = "openai/gpt-oss-120b"


def send_message(
    conversation_id,
    user_id,
    dataset_id,
    user_message
):
    """
    Send a message to Groq and return the AI response.

    Conversation history is stored in MySQL.
    Each conversation belongs to a user and a dataset.
    """

    # 1. Validate user message
    if not isinstance(user_message, str) or not user_message.strip():
        raise ValueError("Message cannot be empty.")

    # 2. Create a conversation if no ID was provided
    if conversation_id is None:
        conversation_id = create_conversation(
            user_id=user_id,
            dataset_id=dataset_id
        )

    # 3. Store the user's message in MySQL
    add_message(
        conversation_id=conversation_id,
        user_id=user_id,
        role="user",
        content=user_message.strip()
    )

    # 4. Retrieve conversation history from MySQL
    history = get_conversation_history(
        conversation_id=conversation_id,
        user_id=user_id
    )

    # 5. Prepare messages for Groq
    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful AI data analyst assistant. "
                "For now, answer general questions conversationally. "
                "Do not invent dataset information or claim to have "
                "queried a database."
            )
        }
    ]

    for message in history:
        messages.append({
            "role": message["role"],
            "content": message["content"]
        })

    # 6. Send conversation to Groq
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        temperature=0.2,
        max_completion_tokens=500
    )

    # 7. Extract AI response
    ai_response = response.choices[0].message.content

    if not ai_response:
        raise RuntimeError("The AI returned an empty response.")

    # 8. Store AI response in MySQL
    add_message(
        conversation_id=conversation_id,
        user_id=user_id,
        role="assistant",
        content=ai_response
    )

    # 9. Return conversation ID and AI response
    return conversation_id, ai_response
