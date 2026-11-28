
from backend.db_connection import test_connection

try:
    result = test_connection()

    print("MySQL connection successful!")
    print("Database:", result[0])
    print("MySQL Version:", result[1])

except Exception as error:
    print("MySQL connection failed.")
    print(error)
