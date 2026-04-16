# --- Standard Library Imports ---
import os

# --- Third-Party Imports ---
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2 import pool


# Lazy-initialize PostgreSQL connection pool, no forced sslmode
_pg_pool = None

def _get_pg_pool():
    global _pg_pool
    if _pg_pool is None:
        db_url = os.getenv("DATABASE_URL")
        if not db_url:
            raise RuntimeError("DATABASE_URL environment variable not set")
        try:
            _pg_pool = pool.SimpleConnectionPool(1, 10, dsn=db_url, cursor_factory=RealDictCursor)
        except Exception as e:
            raise RuntimeError("Failed to initialize DB pool. Check credentials and permissions.") from e
    return _pg_pool


# Get a connection and set RLS session variable if user_id is provided
def get_pg_connection(user_id=None):
    conn = _get_pg_pool().getconn()
    # Always set the session variable, even if user_id is None (clear it)
    with conn.cursor() as cur:
        if user_id is not None:
            cur.execute("SELECT set_config('app.current_user', %s, false)", (str(user_id),))
        else:
            cur.execute("SELECT set_config('app.current_user', '', false)")
    conn.commit()
    return conn

def release_pg_connection(conn):
    # Clear the session variable before returning to pool
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT set_config('app.current_user', '', false)")
        conn.commit()
    except Exception:
        pass
    _get_pg_pool().putconn(conn)

def close_pg_db():
    """Close all connections in the pool and reset the pool."""
    global _pg_pool
    if _pg_pool is not None:
        _pg_pool.closeall()
        _pg_pool = None

def init_pg_db():
    conn = get_pg_connection()
    with conn.cursor() as cur:
        # Advanced users table for authentication
        cur.execute('''CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP,
            failed_attempts INTEGER NOT NULL DEFAULT 0,
            locked_until TIMESTAMP
        )''')
        cur.execute('''CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")

        cur.execute('''CREATE TABLE IF NOT EXISTS trades (
            id SERIAL PRIMARY KEY,
            timestamp TIMESTAMP,
            symbol TEXT NOT NULL,
            action TEXT NOT NULL,
            quantity NUMERIC NOT NULL,
            price NUMERIC NOT NULL,
            order_type TEXT,
            status TEXT,
            consensus REAL,
            signals JSONB,
            fees NUMERIC,
            slippage NUMERIC,
            broker_order_id TEXT,
            raw_response JSONB,
            user_id INTEGER,
            account_id TEXT,
            strategy TEXT,
            error TEXT
        )''')
        cur.execute('''CREATE TABLE IF NOT EXISTS news_signals (
            id SERIAL PRIMARY KEY,
            timestamp TIMESTAMP,
            source TEXT,
            sentiment TEXT,
            score REAL,
            raw_text TEXT
        )''')
        cur.execute('''CREATE TABLE IF NOT EXISTS audit_logs (
            id SERIAL PRIMARY KEY,
            timestamp TIMESTAMP,
            user_id INTEGER,
            action TEXT,
            details JSONB
        )''')
        cur.execute('''CREATE TABLE IF NOT EXISTS portfolio_snapshots (
            id SERIAL PRIMARY KEY,
            timestamp TIMESTAMP,
            user_id INTEGER,
            portfolio JSONB
        )''')
        cur.execute('''CREATE TABLE IF NOT EXISTS alerts (
            id SERIAL PRIMARY KEY,
            timestamp TIMESTAMP,
            type TEXT,
            message TEXT,
            status TEXT DEFAULT 'unread',
            user_id INTEGER
        )''')
        cur.execute('''CREATE TABLE IF NOT EXISTS settings (
            id SERIAL PRIMARY KEY,
            user_id INTEGER,
            key TEXT,
            value TEXT
        )''')
        # Add indexes for performance
        cur.execute('CREATE INDEX IF NOT EXISTS idx_audit_logs_user_id ON audit_logs(user_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_portfolio_snapshots_user_id ON portfolio_snapshots(user_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_alerts_user_id ON alerts(user_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_settings_user_id_key ON settings(user_id, key)')
        # Add composite index for trades (user_id, timestamp)
        cur.execute('CREATE INDEX IF NOT EXISTS idx_trades_user_id_timestamp ON trades(user_id, timestamp)')
        # Enable Row Level Security (RLS) and add policy for all user-specific tables
        user_tables = ["trades", "alerts", "portfolio_snapshots", "settings", "audit_logs"]
        for table in user_tables:
            cur.execute(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')
            cur.execute(f'''
                CREATE POLICY IF NOT EXISTS user_isolation_policy ON {table}
                USING (user_id::text = current_setting('app.current_user', true))
            ''')
        conn.commit()
    release_pg_connection(conn)

if __name__ == "__main__":
    init_pg_db()
