
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.db_connection import engine
from backend.security.password_manager import hash_password


def register_user(username, email, password):
    """
    Register a new user in the database.
    """

    # Validate input
    if not all(isinstance(value, str) for value in [username, email, password]):
        return False, "All fields must contain text."

    username = username.strip()
    email = email.strip().lower()

    if not username or not email or not password:
        return False, "All fields are required."

    if len(username) > 100:
        return False, "Username cannot exceed 100 characters."

    if len(email) > 255 or "@" not in email:
        return False, "Please enter a valid email address."

    # Hash password before storing it
    try:
        password_hash = hash_password(password)
    except ValueError as error:
        return False, str(error)

    # Store user in database
    try:
        with engine.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO users (username, email, password_hash)
                    VALUES (:username, :email, :password_hash)
                """),
                {
                    "username": username,
                    "email": email,
                    "password_hash": password_hash
                }
            )

        return True, "User registered successfully."

    except IntegrityError:
        return False, "An account with this email already exists."

    except SQLAlchemyError:
        return False, "Database error. Please try again."


def get_user_by_email(email):
    """
    Retrieve a user by email address.
    """

    if not isinstance(email, str) or not email.strip():
        return None

    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("""
                    SELECT user_id, username, email, password_hash
                    FROM users
                    WHERE email = :email
                """),
                {"email": email.strip().lower()}
            )

            user = result.mappings().first()

            return dict(user) if user else None

    except SQLAlchemyError:
        return None
