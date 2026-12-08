from backend.security.password_manager import (
    hash_password,
    verify_password
)


password = "MySecurePassword123!"

# Generate password hash
hashed_password = hash_password(password)

print("Original Password:", password)
print("Hashed Password:", hashed_password)

# Test correct password
print(
    "Correct Password:",
    verify_password(password, hashed_password)
)

# Test incorrect password
print(
    "Incorrect Password:",
    verify_password("WrongPassword123!", hashed_password)
)
