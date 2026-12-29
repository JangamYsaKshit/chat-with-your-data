
import json
import logging
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.db_connection import engine


logger = logging.getLogger(__name__)


def _validate_id(value, field_name):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"Invalid {field_name}.")


def _database_error(message, error):
    logger.exception(message)
    raise RuntimeError(
        "A database operation failed. Please try again."
    ) from error


def _json_safe(value):
    """Convert values into JSON-serializable values."""

    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            str(key): _json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]

    if isinstance(value, float):
        import math
        return value if math.isfinite(value) else None

    if value is None or isinstance(value, (str, int, float, bool)):
        return value

    raise ValueError(
        f"Unsupported value: {type(value).__name__}"
    )


# =========================================================
# 1. CREATE CONVERSATION
# =========================================================

def create_conversation(user_id, dataset_id, conversation_title=None):

    _validate_id(user_id, "user ID")
    _validate_id(dataset_id, "dataset ID")

    # Use the default title only when the argument is None.
    if conversation_title is None:
        title = "New Conversation"
    else:
        title = conversation_title

    if not isinstance(title, str) or not title.strip():
        raise ValueError("Conversation title cannot be empty.")

    title = title.strip()

    if len(title) > 255:
        raise ValueError("Conversation title cannot exceed 255 characters.")

    check_query = text("""
        SELECT dataset_id
        FROM datasets
        WHERE dataset_id = :dataset_id
          AND user_id = :user_id
    """)

    insert_query = text("""
        INSERT INTO conversations (user_id, dataset_id, title)
        VALUES (:user_id, :dataset_id, :title)
    """)

    try:
        with engine.begin() as connection:

            dataset = connection.execute(
                check_query,
                {"dataset_id": dataset_id, "user_id": user_id}
            ).fetchone()

            if dataset is None:
                raise ValueError(
                    "Dataset not found or you do not have permission "
                    "to access it."
                )

            result = connection.execute(
                insert_query,
                {
                    "user_id": user_id,
                    "dataset_id": dataset_id,
                    "title": title
                }
            )

            conversation_id = result.lastrowid

        return int(conversation_id)

    except ValueError:
        raise
    except SQLAlchemyError as error:
        _database_error("Conversation creation failed.", error)


# =========================================================
# 2. ADD MESSAGE
# =========================================================

def add_message(
    conversation_id,
    user_id,
    dataset_id,
    role,
    content,
    generated_sql=None,
    query_results=None,
    visualization_metadata=None
):

    _validate_id(conversation_id, "conversation ID")
    _validate_id(user_id, "user ID")
    _validate_id(dataset_id, "dataset ID")

    if role not in ("user", "assistant"):
        raise ValueError("Invalid message role.")

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Message content cannot be empty.")

    if generated_sql is not None and not isinstance(generated_sql, str):
        raise ValueError("Generated SQL must be text or null.")

    serialized_results = None

    if query_results is not None:

        if not isinstance(query_results, dict):
            raise ValueError("Query results must be a dictionary or null.")

        serialized_results = json.dumps(
            _json_safe(query_results),
            ensure_ascii=False,
            allow_nan=False
        )

    serialized_visualization = None

    if visualization_metadata is not None:

        if not isinstance(visualization_metadata, dict):
            raise ValueError(
                "Visualization metadata must be a dictionary or null."
            )

        serialized_visualization = json.dumps(
            _json_safe(visualization_metadata),
            ensure_ascii=False,
            allow_nan=False
        )

    check_query = text("""
        SELECT c.conversation_id
        FROM conversations AS c
        INNER JOIN datasets AS d
            ON c.dataset_id = d.dataset_id
        WHERE c.conversation_id = :conversation_id
          AND c.user_id = :user_id
          AND c.dataset_id = :dataset_id
          AND d.user_id = :user_id
    """)

    insert_query = text("""
        INSERT INTO messages (
            conversation_id,
            role,
            message_content,
            generated_sql,
            query_results,
            visualization_metadata
        )
        VALUES (
            :conversation_id,
            :role,
            :message_content,
            :generated_sql,
            :query_results,
            :visualization_metadata
        )
    """)

    update_query = text("""
        UPDATE conversations
        SET updated_at = CURRENT_TIMESTAMP
        WHERE conversation_id = :conversation_id
          AND user_id = :user_id
          AND dataset_id = :dataset_id
    """)

    try:
        with engine.begin() as connection:

            conversation = connection.execute(
                check_query,
                {
                    "conversation_id": conversation_id,
                    "user_id": user_id,
                    "dataset_id": dataset_id
                }
            ).fetchone()

            if conversation is None:
                raise ValueError(
                    "Conversation not found or you do not have permission "
                    "to access it for this dataset."
                )

            result = connection.execute(
                insert_query,
                {
                    "conversation_id": conversation_id,
                    "role": role,
                    "message_content": content.strip(),
                    "generated_sql": generated_sql,
                    "query_results": serialized_results,
                    "visualization_metadata": serialized_visualization
                }
            )

            connection.execute(
                update_query,
                {
                    "conversation_id": conversation_id,
                    "user_id": user_id,
                    "dataset_id": dataset_id
                }
            )

            message_id = result.lastrowid

        return int(message_id)

    except ValueError:
        raise
    except SQLAlchemyError as error:
        _database_error("Saving conversation message failed.", error)


# =========================================================
# 3. GET CONVERSATION HISTORY
# =========================================================

def get_conversation_history(conversation_id, user_id, dataset_id):

    _validate_id(conversation_id, "conversation ID")
    _validate_id(user_id, "user ID")
    _validate_id(dataset_id, "dataset ID")

    query = text("""
        SELECT
            m.message_id,
            m.role,
            m.message_content AS content,
            m.generated_sql,
            m.query_results,
            m.visualization_metadata,
            m.created_at AS timestamp
        FROM messages AS m
        INNER JOIN conversations AS c
            ON m.conversation_id = c.conversation_id
        INNER JOIN datasets AS d
            ON c.dataset_id = d.dataset_id
        WHERE c.conversation_id = :conversation_id
          AND c.user_id = :user_id
          AND c.dataset_id = :dataset_id
          AND d.user_id = :user_id
        ORDER BY m.created_at ASC, m.message_id ASC
    """)

    check_query = text("""
        SELECT c.conversation_id
        FROM conversations AS c
        INNER JOIN datasets AS d
            ON c.dataset_id = d.dataset_id
        WHERE c.conversation_id = :conversation_id
          AND c.user_id = :user_id
          AND c.dataset_id = :dataset_id
          AND d.user_id = :user_id
    """)

    parameters = {
        "conversation_id": conversation_id,
        "user_id": user_id,
        "dataset_id": dataset_id
    }

    try:
        with engine.connect() as connection:

            conversation = connection.execute(
                check_query, parameters
            ).fetchone()

            if conversation is None:
                raise ValueError(
                    "Conversation not found or you do not have permission "
                    "to access it for this dataset."
                )

            result = connection.execute(query, parameters)
            messages = []

            for row in result.mappings().all():

                message = dict(row)

                # Restore query results.
                stored_results = message.get("query_results")

                if isinstance(stored_results, str):
                    try:
                        message["query_results"] = json.loads(stored_results)
                    except json.JSONDecodeError:
                        logger.exception(
                            "Invalid stored query results for message %s.",
                            message.get("message_id")
                        )
                        message["query_results"] = None

                # Restore visualization metadata.
                stored_visualization = message.get(
                    "visualization_metadata"
                )

                if isinstance(stored_visualization, str):
                    try:
                        message["visualization_metadata"] = json.loads(
                            stored_visualization
                        )
                    except json.JSONDecodeError:
                        logger.exception(
                            "Invalid visualization metadata for message %s.",
                            message.get("message_id")
                        )
                        message["visualization_metadata"] = None

                messages.append(message)

            return messages

    except ValueError:
        raise
    except SQLAlchemyError as error:
        _database_error("Retrieving conversation history failed.", error)


# =========================================================
# 4. GET USER CONVERSATIONS
# =========================================================

def get_user_conversations(user_id, dataset_id):

    _validate_id(user_id, "user ID")
    _validate_id(dataset_id, "dataset ID")

    query = text("""
        SELECT
            c.conversation_id,
            c.title,
            c.created_at,
            c.updated_at
        FROM conversations AS c
        INNER JOIN datasets AS d
            ON c.dataset_id = d.dataset_id
        WHERE c.user_id = :user_id
          AND c.dataset_id = :dataset_id
          AND d.user_id = :user_id
        ORDER BY c.updated_at DESC, c.created_at DESC
    """)

    try:
        with engine.connect() as connection:

            result = connection.execute(
                query,
                {"user_id": user_id, "dataset_id": dataset_id}
            )

            return [
                dict(row)
                for row in result.mappings().all()
            ]

    except SQLAlchemyError as error:
        _database_error("Retrieving user conversations failed.", error)


# =========================================================
# 5. RENAME CONVERSATION
# =========================================================

def rename_conversation(conversation_id, user_id, new_title):

    _validate_id(conversation_id, "conversation ID")
    _validate_id(user_id, "user ID")

    if not isinstance(new_title, str):
        raise ValueError("Conversation title must be text.")

    new_title = new_title.strip()

    if not new_title:
        raise ValueError("Conversation title cannot be empty.")

    if len(new_title) > 255:
        raise ValueError("Conversation title cannot exceed 255 characters.")

    query = text("""
        UPDATE conversations AS c
        INNER JOIN datasets AS d
            ON c.dataset_id = d.dataset_id
        SET c.title = :title,
            c.updated_at = CURRENT_TIMESTAMP
        WHERE c.conversation_id = :conversation_id
          AND c.user_id = :user_id
          AND d.user_id = :user_id
    """)

    try:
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

    except ValueError:
        raise
    except SQLAlchemyError as error:
        _database_error("Renaming conversation failed.", error)


# =========================================================
# 6. DELETE CONVERSATION
# =========================================================

def clear_conversation(conversation_id, user_id):

    _validate_id(conversation_id, "conversation ID")
    _validate_id(user_id, "user ID")

    query = text("""
        DELETE c
        FROM conversations AS c
        INNER JOIN datasets AS d
            ON c.dataset_id = d.dataset_id
        WHERE c.conversation_id = :conversation_id
          AND c.user_id = :user_id
          AND d.user_id = :user_id
    """)

    try:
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

    except ValueError:
        raise
    except SQLAlchemyError as error:
        _database_error("Deleting conversation failed.", error)
