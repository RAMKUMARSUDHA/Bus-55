"""
Database Helper Module
Provides SQLite-based collections that mimic pymongo's interface.
Used as a fallback when MongoDB Atlas is not reachable.
"""

import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'naughty55.db')


def init_sqlite_db():
    """Create the SQLite database and tables if they don't exist."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fullname TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password BLOB NOT NULL,
            created_at TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            complaint TEXT NOT NULL,
            submitted_by TEXT NOT NULL,
            created_at TEXT,
            status TEXT DEFAULT 'Pending'
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS stops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stop_number INTEGER NOT NULL,
            stop_name TEXT NOT NULL,
            arrival_time TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            role TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT NOT NULL,
            avatar TEXT NOT NULL,
            order_num INTEGER NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()
    print("[OK] SQLite database initialized at:", DB_PATH)


class SQLiteCursor:
    """Mimics pymongo cursor with sort() and list() support."""

    def __init__(self, db_path, table_name, query=None):
        self.db_path = db_path
        self.table_name = table_name
        self.query = query or {}
        self._sort_field = None
        self._sort_order = 'ASC'

    def sort(self, field, direction=-1):
        self._sort_field = field
        self._sort_order = 'DESC' if direction == -1 else 'ASC'
        return self

    def _execute(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        if self.query:
            conditions = ' AND '.join([f"{k} = ?" for k in self.query.keys()])
            sql = f"SELECT * FROM {self.table_name} WHERE {conditions}"
            params = list(self.query.values())
        else:
            sql = f"SELECT * FROM {self.table_name}"
            params = []

        if self._sort_field:
            sql += f" ORDER BY {self._sort_field} {self._sort_order}"

        cursor.execute(sql, params)
        rows = cursor.fetchall()
        conn.close()

        results = []
        for row in rows:
            result = dict(row)
            if 'created_at' in result and isinstance(result['created_at'], str):
                try:
                    result['created_at'] = datetime.strptime(result['created_at'], '%Y-%m-%d %H:%M:%S.%f')
                except (ValueError, TypeError):
                    try:
                        result['created_at'] = datetime.strptime(result['created_at'], '%Y-%m-%d %H:%M:%S')
                    except (ValueError, TypeError):
                        pass
            results.append(result)
        return results

    def __iter__(self):
        return iter(self._execute())


class SQLiteCollection:
    """A wrapper that mimics basic pymongo collection operations using SQLite."""

    def __init__(self, table_name):
        self.db_path = DB_PATH
        self.table_name = table_name

    def find_one(self, query=None):
        """Find a single document matching the query."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        if query:
            conditions = ' AND '.join([f"{k} = ?" for k in query.keys()])
            cursor.execute(
                f"SELECT * FROM {self.table_name} WHERE {conditions} LIMIT 1",
                list(query.values())
            )
        else:
            cursor.execute(f"SELECT * FROM {self.table_name} LIMIT 1")
            
        row = cursor.fetchone()
        conn.close()

        if row:
            result = dict(row)
            if 'created_at' in result and isinstance(result['created_at'], str):
                try:
                    result['created_at'] = datetime.strptime(result['created_at'], '%Y-%m-%d %H:%M:%S.%f')
                except (ValueError, TypeError):
                    pass
            return result
        return None

    def insert_one(self, document):
        """Insert a single document."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        processed = {}
        for key, value in document.items():
            if isinstance(value, datetime):
                processed[key] = value.strftime('%Y-%m-%d %H:%M:%S.%f')
            else:
                processed[key] = value

        columns = ', '.join(processed.keys())
        placeholders = ', '.join(['?'] * len(processed))
        cursor.execute(
            f"INSERT INTO {self.table_name} ({columns}) VALUES ({placeholders})",
            list(processed.values())
        )
        conn.commit()
        conn.close()

    def find(self, query=None):
        """Find documents matching the query. Returns a cursor-like object."""
        return SQLiteCursor(self.db_path, self.table_name, query)

    def update_one(self, query, update):
        """Update a single document matching the query."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Handle MongoDB-style $set operator
        set_data = update.get('$set', update)
        set_clause = ', '.join([f"{k} = ?" for k in set_data.keys()])
        set_values = list(set_data.values())

        conditions = ' AND '.join([f"{k} = ?" for k in query.keys()])
        query_values = list(query.values())

        cursor.execute(
            f"UPDATE {self.table_name} SET {set_clause} WHERE {conditions}",
            set_values + query_values
        )
        conn.commit()
        conn.close()

    def delete_one(self, query):
        """Delete a single document matching the query."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        conditions = ' AND '.join([f"{k} = ?" for k in query.keys()])
        cursor.execute(
            f"DELETE FROM {self.table_name} WHERE {conditions}",
            list(query.values())
        )
        conn.commit()
        conn.close()

    def count(self, query=None):
        """Count documents matching the query."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        if query:
            conditions = ' AND '.join([f"{k} = ?" for k in query.keys()])
            cursor.execute(
                f"SELECT COUNT(*) FROM {self.table_name} WHERE {conditions}",
                list(query.values())
            )
        else:
            cursor.execute(f"SELECT COUNT(*) FROM {self.table_name}")

        count = cursor.fetchone()[0]
        conn.close()
        return count
