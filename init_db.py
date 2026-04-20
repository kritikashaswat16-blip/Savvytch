"""
Savvytch - Database Initialization Script
Executes savvytch_db.sql to setup schema, triggers, views and seed data.
"""

import os
import sys
from sqlalchemy import text
from database import engine

# Add the parent directory to sys.path to find the SQL file if needed
# But we know the absolute path or can just go up.
SQL_FILE_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "savvytch_db.sql"))

def init_db():
    if not os.path.exists(SQL_FILE_PATH):
        print(f"Error: SQL file not found at {SQL_FILE_PATH}")
        return

    print(f"Reading SQL file: {SQL_FILE_PATH}...")
    with open(SQL_FILE_PATH, "r", encoding="utf-8") as f:
        sql_commands = f.read()

    print("Connecting to database and executing SQL...")
    try:
        # We use a raw connection to avoid SQLAlchemy's text() parsing colons (::) 
        # which are found in PostgreSQL type casts.
        raw_conn = engine.raw_connection()
        try:
            cursor = raw_conn.cursor()
            # Clear the database for a clean start
            print("Cleaning existing schema for a fresh start...")
            cursor.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
            
            print("Applying SQL schema and seed data...")
            cursor.execute(sql_commands)
            raw_conn.commit()
            print("Database initialized successfully!")
        finally:
            raw_conn.close()
    except Exception as e:
        print(f"Error during database initialization: {e}")

if __name__ == "__main__":
    init_db()
