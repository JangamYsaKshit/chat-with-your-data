
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.db_connection import engine
from backend.security.password_manager import (
    hash_password,
    verify_password
)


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


def change_user_password(user_id, current_password, new_password):
    """
    Change the password of an existing user.

    The current password must be verified before the new password
    is stored.

    Returns:
        (True, success_message) if the password is changed.
        (False, error_message) if the operation fails.
    """

    # Validate user ID
    if (
        not isinstance(user_id, int)
        or isinstance(user_id, bool)
        or user_id <= 0
    ):
        return False, "Invalid user account."

    # Validate password inputs
    if not isinstance(current_password, str) or not isinstance(new_password, str):
        return False, "Password fields must contain text."

    if not current_password or not new_password:
        return False, "All password fields are required."

    if current_password == new_password:
        return False, "Your new password must be different from your current password."

    # Generate the new password hash
    try:
        new_password_hash = hash_password(new_password)
    except ValueError as error:
        return False, str(error)

    # Verify the current password and update the account
    try:
        with engine.begin() as connection:

            # Lock the account row while changing its password.
            result = connection.execute(
                text("""
                    SELECT password_hash
                    FROM users
                    WHERE user_id = :user_id
                    FOR UPDATE
                """),
                {"user_id": user_id}
            )

            user = result.mappings().first()

            if user is None:
                return False, "User account not found."

            # Verify current password
            if not verify_password(
                current_password,
                user["password_hash"]
            ):
                return False, "Current password is incorrect."

            # Update password hash
            connection.execute(
                text("""
                    UPDATE users
                    SET password_hash = :password_hash
                    WHERE user_id = :user_id
                """),
                {
                    "password_hash": new_password_hash,
                    "user_id": user_id
                }
            )

        return True, "Password changed successfully."

    except SQLAlchemyError:
        return False, "Database error. Please try again."
