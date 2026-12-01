
from uuid import uuid4
from datetime import datetime, timezone


# Temporary in-memory conversation storage
conversations = {}


def create_conversation():
    """Create a new conversation."""

    conversation_id = str(uuid4())

    conversations[conversation_id] = {
        "created_at": datetime.now(timezone.utc),
        "messages": []
    }

    return conversation_id


def add_message(conversation_id, role, content):
    """Add a message to an existing conversation."""

    if conversation_id not in conversations:
        raise ValueError("Conversation not found.")

    if role not in ["user", "assistant"]:
        raise ValueError("Invalid message role.")

    conversations[conversation_id]["messages"].append({
        "role": role,
        "content": content,
        "timestamp": datetime.now(timezone.utc)
    })


def get_conversation_history(conversation_id):
    """Retrieve conversation messages."""

    if conversation_id not in conversations:
        raise ValueError("Conversation not found.")

    return conversations[conversation_id]["messages"]


def clear_conversation(conversation_id):
    """Delete a conversation."""

    if conversation_id not in conversations:
        raise ValueError("Conversation not found.")

    del conversations[conversation_id]

    return True
