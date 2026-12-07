
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.db_connection import engine
from backend.security.password_manager import (
    hash_password,
    verify_password,
    validate_password
)


def register_user(username, email, password):
    """
    Register a new user in the database.

    Returns:
        (True, success_message) if registration succeeds.
        (False, error_message) if registration fails.
    """

    # Validate input types
    if not all(
        isinstance(value, str)
        for value in (username, email, password)
    ):
        return False, "All fields must contain text."

    username = username.strip()
    email = email.strip().lower()

    # Validate required fields
    if not username or not email or not password:
        return False, "All fields are required."

    # Validate username
    if len(username) > 100:
        return False, "Username cannot exceed 100 characters."

    # Basic email validation
    if (
        len(email) > 255
        or email.count("@") != 1
        or " " in email
        or "." not in email.split("@")[-1]
    ):
        return False, "Please enter a valid email address."

    # Validate password strength
    is_valid, message = validate_password(password)

    if not is_valid:
        return False, message

    # Hash password
    try:
        password_hash = hash_password(password)

    except ValueError as error:
        return False, str(error)

    # Insert user into database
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

    Returns:
        User dictionary if found.
        None if the user does not exist.

    Raises:
        SQLAlchemyError if a database error occurs.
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
        raise


def change_user_password(user_id, current_password, new_password):
    """
    Change the password of an existing user.

    The current password must be verified before updating.

    Returns:
        (True, success_message) if the password changes.
        (False, error_message) if the operation fails.
    """

    # Validate user ID
    if (
        not isinstance(user_id, int)
        or isinstance(user_id, bool)
        or user_id <= 0
    ):
        return False, "Invalid user account."

    # Validate password input types
    if (
        not isinstance(current_password, str)
        or not isinstance(new_password, str)
    ):
        return False, "Password fields must contain text."

    # Validate required fields
    if not current_password or not new_password:
        return False, "All password fields are required."

    # Prevent reuse of current password
    if current_password == new_password:
        return False, (
            "Your new password must be different "
            "from your current password."
        )

    # Validate new password strength
    is_valid, message = validate_password(new_password)

    if not is_valid:
        return False, message

    # Hash new password
    try:
        new_password_hash = hash_password(new_password)

    except ValueError as error:
        return False, str(error)

    # Verify current password and update database
    try:
        with engine.begin() as connection:

            # Lock user account during password change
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

            # Update password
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
