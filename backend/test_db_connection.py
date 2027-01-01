
from backend.db_connection import test_connection as check_mysql_connection


def main():
    try:
        result = check_mysql_connection()

        print("MySQL connection successful!")
        print("Database:", result[0])
        print("MySQL Version:", result[1])

    except Exception as error:
        print("MySQL connection failed.")
        print(error)


if __name__ == "__main__":
    main()
