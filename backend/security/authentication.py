
from sqlalchemy.exc import SQLAlchemyError

from backend.security.password_manager import verify_password
from backend.security.user_manager import get_user_by_email


def authenticate_user(email, password):
    """
    Authenticate a user using their email and password.

    Returns:
        (True, user_details) if authentication succeeds.
        (False, error_message) if authentication fails.
    """

    if not isinstance(email, str) or not isinstance(password, str):
        return False, "Invalid email or password."

    email = email.strip().lower()

    if not email or not password:
        return False, "Email and password are required."

    try:
        # Retrieve user account
        user = get_user_by_email(email)

        if user is None:
            return False, "Invalid email or password."

        # Verify submitted password
        password_is_valid = verify_password(
            password,
            user["password_hash"]
        )

        if not password_is_valid:
            return False, "Invalid email or password."

        # Return safe user details without password hash
        authenticated_user = {
            "user_id": user["user_id"],
            "username": user["username"],
            "email": user["email"]
        }

        return True, authenticated_user

    except SQLAlchemyError:
        return False, (
            "Unable to connect to the database. "
            "Please try again."
        )
