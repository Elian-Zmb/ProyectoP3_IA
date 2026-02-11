# controller/database.py
import pyodbc

def get_db_connection():
    server = 'DESKTOP-H27RCOK,1433' 
    database = 'SmartChestDB'
    conn_str = (
        f"Driver={{ODBC Driver 17 for SQL Server}};"
        f"Server={server};"
        f"Database={database};"
        f"Trusted_Connection=yes;"
        "Encrypt=no;"
    )
    try:
        return pyodbc.connect(conn_str)
    except pyodbc.Error as e:
        print(f"Error de conexión a SQL Server: {e}")
        return None