import sqlite3
import threading

# Simple connection pool for SQLite (single-threaded, demo only)
class SQLiteConnectionPool:
    def __init__(self, db_path, pool_size=5):
        self.db_path = db_path
        self.pool = []
        self.lock = threading.Lock()
        for _ in range(pool_size):
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self.pool.append(conn)

    def get_conn(self):
        with self.lock:
            if self.pool:
                return self.pool.pop()
            else:
                # Create new if pool is empty
                conn = sqlite3.connect(self.db_path, check_same_thread=False)
                conn.row_factory = sqlite3.Row
                return conn

    def return_conn(self, conn):
        with self.lock:
            self.pool.append(conn)

# Singleton pool instance
sqlite_pool = SQLiteConnectionPool('db/trades.db', pool_size=5)

def get_db_connection():
    return sqlite_pool.get_conn()

def release_db_connection(conn):
    sqlite_pool.return_conn(conn)

def init_db():
    conn = get_db_connection()
    conn.execute('''CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        action TEXT,
        consensus REAL,
        signals TEXT
    )''')
    conn.commit()
    release_db_connection(conn)

if __name__ == "__main__":
    init_db()
