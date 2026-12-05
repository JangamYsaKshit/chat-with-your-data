from argon2 import PasswordHasher
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError
)


# Create Argon2 password hasher
password_hasher = PasswordHasher()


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