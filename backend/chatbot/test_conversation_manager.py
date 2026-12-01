
from backend.chatbot.conversation_manager import (
    create_conversation,
    add_message,
    get_conversation_history,
    clear_conversation
)


# 1. Create conversation
conversation_id = create_conversation()
print("Conversation ID:", conversation_id)


# 2. Add messages
add_message(conversation_id, "user", "Show total revenue.")

add_message(
    conversation_id,
    "assistant",
    "The total revenue is €15,000."
)


# 3. Retrieve history
history = get_conversation_history(conversation_id)

print("\nConversation History:")

for message in history:
    print(message["role"], ":", message["content"])


# 4. Clear conversation
clear_conversation(conversation_id)

print("\nConversation deleted successfully.")
