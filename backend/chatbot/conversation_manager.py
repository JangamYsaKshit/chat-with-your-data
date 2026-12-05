
from sqlalchemy import text

from backend.db_connection import engine


# =========================================================
# 1. CREATE CONVERSATION
# =========================================================

def create_conversation(
    user_id,
    dataset_id,
    conversation_title=None
):
    """
    Create a new conversation for a user and dataset.

    Verifies that the dataset belongs to the user.
    Returns the newly created conversation ID.
    """

    check_dataset_query = text("""
        SELECT dataset_id
        FROM datasets
        WHERE dataset_id = :dataset_id
          AND user_id = :user_id
    """)

    insert_conversation_query = text("""
        INSERT INTO conversations (
            user_id,
            dataset_id,
            title
        )
        VALUES (
            :user_id,
            :dataset_id,
            :title
        )
    """)

    title = conversation_title or "New Conversation"

    with engine.begin() as connection:

        dataset = connection.execute(
            check_dataset_query,
            {
                "dataset_id": dataset_id,
                "user_id": user_id
            }
        ).fetchone()

        if dataset is None:
            raise ValueError(
                "Dataset not found or you do not have permission "
                "to access it."
            )

        result = connection.execute(
            insert_conversation_query,
            {
                "user_id": user_id,
                "dataset_id": dataset_id,
                "title": title
            }
        )

        conversation_id = result.lastrowid

    return int(conversation_id)


# =========================================================
# 2. ADD MESSAGE
# =========================================================

def add_message(
    conversation_id,
    user_id,
    role,
    content,
    generated_sql=None
):
    """
    Save a user or assistant message to MySQL.

    Verifies that the conversation belongs to the user.
    Updates the conversation's updated_at timestamp.
    """

    if role not in ("user", "assistant"):
        raise ValueError(
            "Invalid message role. Use 'user' or 'assistant'."
        )

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Message content cannot be empty.")

    check_conversation_query = text("""
        SELECT conversation_id
        FROM conversations
        WHERE conversation_id = :conversation_id
          AND user_id = :user_id
    """)

    insert_message_query = text("""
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
    """)

    update_conversation_query = text("""
        UPDATE conversations
        SET updated_at = CURRENT_TIMESTAMP
        WHERE conversation_id = :conversation_id
          AND user_id = :user_id
    """)

    with engine.begin() as connection:

        conversation = connection.execute(
            check_conversation_query,
            {
                "conversation_id": conversation_id,
                "user_id": user_id
            }
        ).fetchone()

        if conversation is None:
            raise ValueError(
                "Conversation not found or you do not have permission "
                "to access it."
            )

        result = connection.execute(
            insert_message_query,
            {
                "conversation_id": conversation_id,
                "role": role,
                "message_content": content.strip(),
                "generated_sql": generated_sql
            }
        )

        connection.execute(
            update_conversation_query,
            {
                "conversation_id": conversation_id,
                "user_id": user_id
            }
        )

        message_id = result.lastrowid

    return int(message_id)


# =========================================================
# 3. GET CONVERSATION HISTORY
# =========================================================

def get_conversation_history(
    conversation_id,
    user_id
):
    """
    Retrieve all messages from a conversation.

    Returns messages in chronological order.
    Only the conversation owner can retrieve its messages.
    """

    query = text("""
        SELECT
            m.message_id,
            m.role,
            m.message_content AS content,
            m.generated_sql,
            m.created_at AS timestamp
        FROM messages AS m
        INNER JOIN conversations AS c
            ON m.conversation_id = c.conversation_id
        WHERE c.conversation_id = :conversation_id
          AND c.user_id = :user_id
        ORDER BY m.created_at ASC, m.message_id ASC
    """)

    with engine.connect() as connection:

        result = connection.execute(
            query,
            {
                "conversation_id": conversation_id,
                "user_id": user_id
            }
        )

        return [
            dict(row)
            for row in result.mappings().all()
        ]


# =========================================================
# 4. GET USER CONVERSATIONS
# =========================================================

def get_user_conversations(
    user_id,
    dataset_id
):
    """
    Retrieve conversations belonging to a user and dataset.

    Most recently updated conversations appear first.
    """

    query = text("""
        SELECT
            conversation_id,
            title,
            created_at,
            updated_at
        FROM conversations
        WHERE user_id = :user_id
          AND dataset_id = :dataset_id
        ORDER BY updated_at DESC, created_at DESC
    """)

    with engine.connect() as connection:

        result = connection.execute(
            query,
            {
                "user_id": user_id,
                "dataset_id": dataset_id
            }
        )

        return [
            dict(row)
            for row in result.mappings().all()
        ]


# =========================================================
# 5. RENAME CONVERSATION
# =========================================================

def rename_conversation(
    conversation_id,
    user_id,
    new_title
):
    """
    Rename an existing conversation.

    Validates the title and verifies conversation ownership.
    Updates the updated_at timestamp.
    """

    if not isinstance(new_title, str):
        raise ValueError(
            "Conversation title must be text."
        )

    new_title = new_title.strip()

    if not new_title:
        raise ValueError(
            "Conversation title cannot be empty."
        )

    if len(new_title) > 255:
        raise ValueError(
            "Conversation title cannot exceed 255 characters."
        )

    query = text("""
        UPDATE conversations
        SET
            title = :title,
            updated_at = CURRENT_TIMESTAMP
        WHERE conversation_id = :conversation_id
          AND user_id = :user_id
    """)

    with engine.begin() as connection:

        result = connection.execute(
            query,
            {
                "conversation_id": conversation_id,
                "user_id": user_id,
                "title": new_title
            }
        )

        if result.rowcount == 0:
            raise ValueError(
                "Conversation not found or you do not have permission "
                "to rename it."
            )

    return {
        "success": True,
        "message": "Conversation renamed successfully."
    }


# =========================================================
# 6. DELETE CONVERSATION
# =========================================================

def clear_conversation(
    conversation_id,
    user_id
):
    """
    Delete a conversation belonging to a user.

    Associated messages are expected to be deleted through
    the database's ON DELETE CASCADE foreign-key constraint.
    """

    query = text("""
        DELETE FROM conversations
        WHERE conversation_id = :conversation_id
          AND user_id = :user_id
    """)

    with engine.begin() as connection:

        result = connection.execute(
            query,
            {
                "conversation_id": conversation_id,
                "user_id": user_id
            }
        )

        if result.rowcount == 0:
            raise ValueError(
                "Conversation not found or you do not have permission "
                "to delete it."
            )

    return {
        "success": True,
        "message": "Conversation deleted successfully."
    }
