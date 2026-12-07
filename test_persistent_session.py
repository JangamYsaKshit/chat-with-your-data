
from backend.security.session_manager import (
    create_persistent_session,
    validate_persistent_session,
    revoke_persistent_session,
)

# Replace this with an existing user_id from your users table.
TEST_USER_ID = 1

print("\n===== PERSISTENT SESSION TEST =====")

# 1. Create a session
success, result = create_persistent_session(TEST_USER_ID)

if not success:
    print("Session creation failed:", result)
    raise SystemExit(1)

session_token = result
print("1. Session created successfully.")

# 2. Validate the session
user = validate_persistent_session(session_token)

if user:
    print("2. Session validation successful.")
    print("   Username:", user["username"])
    print("   Email:", user["email"])
else:
    print("2. Session validation failed.")
    raise SystemExit(1)

# 3. Revoke the session
revoked = revoke_persistent_session(session_token)

if revoked:
    print("3. Session revoked successfully.")
else:
    print("3. Session revocation failed.")
    raise SystemExit(1)

# 4. Validate again after revocation
user_after_logout = validate_persistent_session(session_token)

if user_after_logout is None:
    print("4. Revocation verification successful.")
else:
    print("4. ERROR: Revoked session is still valid.")

print("\n===== TEST COMPLETED =====")
