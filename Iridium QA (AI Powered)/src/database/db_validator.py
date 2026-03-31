import sqlite3
import os
from typing import List, Dict, Any, Optional
from colorama import Fore, Style

class DBValidator:
    def __init__(self, db_path: str = "iridium_test.db"):
        self.db_path = db_path
        self._initialize_db()

    def _initialize_db(self):
        conn = self._connect()
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS test_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                user TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS test_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id TEXT NOT NULL,
                user TEXT NOT NULL,
                item_count INTEGER,
                total_amount REAL,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS api_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                endpoint TEXT NOT NULL,
                method TEXT NOT NULL,
                status_code INTEGER,
                response_time REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()
        conn.close()
        print(f"{Fore.GREEN}Database initialized: {self.db_path}{Style.RESET_ALL}")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def insert_session(self, session_id: str, user: str, status: str = "active"):
        conn = self._connect()
        conn.execute(
            "INSERT INTO test_sessions (session_id, user, status) VALUES (?, ?, ?)",
            (session_id, user, status)
        )
        conn.commit()
        conn.close()
        print(f"{Fore.CYAN}Session recorded: {session_id}{Style.RESET_ALL}")

    def insert_order(self, order_id: str, user: str, item_count: int, total: float):
        conn = self._connect()
        conn.execute(
            "INSERT INTO test_orders (order_id, user, item_count, total_amount) VALUES (?, ?, ?, ?)",
            (order_id, user, item_count, total)
        )
        conn.commit()
        conn.close()
        print(f"{Fore.CYAN}Order recorded: {order_id}{Style.RESET_ALL}")

    def log_api_call(self, endpoint: str, method: str, status_code: int, response_time: float):
        conn = self._connect()
        conn.execute(
            "INSERT INTO api_logs (endpoint, method, status_code, response_time) VALUES (?, ?, ?, ?)",
            (endpoint, method, status_code, response_time)
        )
        conn.commit()
        conn.close()

    def session_exists(self, session_id: str) -> bool:
        conn = self._connect()
        cursor = conn.execute(
            "SELECT COUNT(*) FROM test_sessions WHERE session_id = ?",
            (session_id,)
        )
        count = cursor.fetchone()[0]
        conn.close()
        return count > 0

    def order_exists(self, order_id: str) -> bool:
        conn = self._connect()
        cursor = conn.execute(
            "SELECT COUNT(*) FROM test_orders WHERE order_id = ?",
            (order_id,)
        )
        count = cursor.fetchone()[0]
        conn.close()
        return count > 0

    def get_all_sessions(self) -> List[Dict]:
        conn = self._connect()
        conn.row_factory = sqlite3.Row
        cursor = conn.execute("SELECT * FROM test_sessions ORDER BY created_at DESC")
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows

    def get_api_stats(self) -> Dict:
        conn = self._connect()
        cursor = conn.execute("""
            SELECT
                COUNT(*) as total_calls,
                AVG(response_time) as avg_response_time,
                MIN(response_time) as min_response_time,
                MAX(response_time) as max_response_time
            FROM api_logs
        """)
        row = cursor.fetchone()
        conn.close()
        return {
            "total_calls": row[0],
            "avg_response_time": round(row[1] or 0, 3),
            "min_response_time": round(row[2] or 0, 3),
            "max_response_time": round(row[3] or 0, 3)
        }

    def cleanup(self):
        if os.path.exists(self.db_path):
            os.remove(self.db_path)
            print(f"{Fore.YELLOW}Database cleaned up{Style.RESET_ALL}")
