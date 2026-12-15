
import mysql.connector
from mysql.connector import Error


def get_mysql_connection():

    db_config = {
        "host": "localhost",
        "user": "root",
        "password": input("Enter MySQL root password: "),
        "database": "maritime_intelligence",
        "autocommit": False
    }

    try:

        connection = mysql.connector.connect(**db_config)

        if connection.is_connected():
            print("MySQL connection successful.")
            return connection

        raise ConnectionError("MySQL connection failed.")

    except Error as e:
        print(f"MySQL connection error: {e}")
        raise
