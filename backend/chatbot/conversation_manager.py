
from sqlalchemy import text

from backend.db_connection import engine


def create_conversation(user_id, dataset_id, conversation_title=None):
    """
    Create a new conversation in MySQL.

    The user must own the selected dataset.

    Returns:
        int: The newly created conversation ID.
    """

    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("Invalid user ID.")

    if not isinstance(dataset_id, int) or dataset_id <= 0:
        raise ValueError("Invalid dataset ID.")

    if conversation_title is not None:
        if not isinstance(conversation_title, str):
            raise ValueError("Conversation title must be a string.")

        conversation_title = conversation_title.strip() or None

    with engine.begin() as connection:

        # Verify that the dataset belongs to this user.
        dataset = connection.execute(
            text("""
                SELECT dataset_id
                FROM datasets
                WHERE dataset_id = :dataset_id
                  AND user_id = :user_id
            """),
            {
                "dataset_id": dataset_id,
                "user_id": user_id
            }
        ).fetchone()

        if dataset is None:
            raise ValueError(
                "Dataset not found or you do not have permission to access it."
            )

        # Create the conversation.
        result = connection.execute(
            text("""
                INSERT INTO conversations (
                    user_id,
                    dataset_id,
                    conversation_title
                )
                VALUES (
                    :user_id,
                    :dataset_id,
                    :conversation_title
                )
            """),
            {
                "user_id": user_id,
                "dataset_id": dataset_id,
                "conversation_title": conversation_title
            }
        )

        conversation_id = result.lastrowid

    return conversation_id


def add_message(
    conversation_id,
    user_id,
    role,
    content,
    generated_sql=None
):
    """
    Save a message in MySQL.

    Only the owner of the conversation can add messages.
    """

    if not isinstance(conversation_id, int) or conversation_id <= 0:
        raise ValueError("Invalid conversation ID.")

    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("Invalid user ID.")

    if role not in ["user", "assistant"]:
        raise ValueError("Invalid message role.")

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Message content cannot be empty.")

    with engine.begin() as connection:

        # Verify conversation ownership.
        conversation = connection.execute(
            text("""
                SELECT conversation_id
                FROM conversations
                WHERE conversation_id = :conversation_id
                  AND user_id = :user_id
            """),
            {
                "conversation_id": conversation_id,
                "user_id": user_id
            }
        ).fetchone()

        if conversation is None:
            raise ValueError(
                "Conversation not found or you do not have permission to access it."
            )

        # Insert the message.
        connection.execute(
            text("""
                INSERT INTO messages (
                    conversation_id,
                    role,
                    message_content,
                    generated_sql
                )
                VALUES (
                    :conversation_id,
                    :role,
                    :message_content,
                    :generated_sql
                )
            """),
            {
                "conversation_id": conversation_id,
                "role": role,
                "message_content": content.strip(),
                "generated_sql": generated_sql
            }
        )

        # Update the conversation's updated_at timestamp.
        connection.execute(
            text("""
                UPDATE conversations
                SET updated_at = CURRENT_TIMESTAMP
                WHERE conversation_id = :conversation_id
            """),
            {
                "conversation_id": conversation_id
            }
        )

    return True


def get_conversation_history(conversation_id, user_id):
    """
    Retrieve conversation messages from MySQL.

    Only the conversation owner can retrieve its messages.
    Returns messages in chronological order.
    """

    if not isinstance(conversation_id, int) or conversation_id <= 0:
        raise ValueError("Invalid conversation ID.")

    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("Invalid user ID.")

    with engine.connect() as connection:

        # Verify conversation ownership.
        conversation = connection.execute(
            text("""
                SELECT conversation_id
                FROM conversations
                WHERE conversation_id = :conversation_id
                  AND user_id = :user_id
            """),
            {
                "conversation_id": conversation_id,
                "user_id": user_id
            }
        ).fetchone()

        if conversation is None:
            raise ValueError(
                "Conversation not found or you do not have permission to access it."
            )

        # Retrieve messages.
        result = connection.execute(
            text("""
                SELECT
                    message_id,
                    role,
                    message_content,
                    generated_sql,
                    created_at
                FROM messages
                WHERE conversation_id = :conversation_id
                ORDER BY created_at ASC, message_id ASC
            """),
            {
                "conversation_id": conversation_id
            }
        )

        messages = [
            {
                "message_id": row.message_id,
                "role": row.role,
                "content": row.message_content,
                "generated_sql": row.generated_sql,
                "timestamp": row.created_at
            }
            for row in result
        ]

    return messages


def clear_conversation(conversation_id, user_id):
    """
    Delete a conversation from MySQL.

    Its messages are automatically deleted because the
    messages table uses ON DELETE CASCADE.
    """

    if not isinstance(conversation_id, int) or conversation_id <= 0:
        raise ValueError("Invalid conversation ID.")

    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("Invalid user ID.")

    with engine.begin() as connection:

        result = connection.execute(
            text("""
                DELETE FROM conversations
                WHERE conversation_id = :conversation_id
                  AND user_id = :user_id
            """),
            {
                "conversation_id": conversation_id,
                "user_id": user_id
            }
        )

        if result.rowcount == 0:
            raise ValueError(
                "Conversation not found or you do not have permission to delete it."
            )

    return True
