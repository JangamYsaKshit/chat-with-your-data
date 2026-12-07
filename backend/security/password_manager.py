
import re

from argon2 import PasswordHasher
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError
)


# Create Argon2 password hasher
password_hasher = PasswordHasher()


def validate_password(password):
    """
    Validate password strength.

    Requirements:
    - Minimum 8 characters
    - Maximum 128 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one number
    - At least one special character
    """

    if not isinstance(password, str):
        return False, "Password must contain text."

    if len(password) < 8:
        return False, "Password must contain at least 8 characters."

    if len(password) > 128:
        return False, "Password cannot exceed 128 characters."

    if not re.search(r"[A-Z]", password):
        return False, "Password must contain an uppercase letter."

    if not re.search(r"[a-z]", password):
        return False, "Password must contain a lowercase letter."

    if not re.search(r"\d", password):
        return False, "Password must contain a number."

    if not re.search(r"[^A-Za-z0-9]", password):
        return False, "Password must contain a special character."

    return True, "Password is valid."


def hash_password(password):
    """
    Hash a plain-text password using Argon2.
    """

    if not isinstance(password, str) or not password:
        raise ValueError("Password cannot be empty.")

    return password_hasher.hash(password)


def verify_password(password, stored_hash):
    """
    Verify a password against its stored Argon2 hash.
    """

    if not isinstance(password, str) or not isinstance(stored_hash, str):
        return False

    try:
        return password_hasher.verify(stored_hash, password)

    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
