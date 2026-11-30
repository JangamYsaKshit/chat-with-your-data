USE chat_with_your_data;

INSERT IGNORE INTO users (
    username,
    email,
    password_hash
)
VALUES (
    'dev_user',
    'dev@example.local',
    'DEV_ONLY_NOT_FOR_AUTH'
);

SELECT user_id, username, email
FROM users
WHERE email = 'dev@example.local';