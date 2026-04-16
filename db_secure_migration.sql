-- Secure Database Migration Script: Security, Integrity, and Performance Hardening

-- 1. Change default credentials (manual step, not SQL)
--    Update docker-compose.yml and .env to use a strong password for POSTGRES_PASSWORD

-- 2. Enforce SSL (manual: configure PostgreSQL for SSL, add sslmode=require to DATABASE_URL)

-- 3. Enable Row-Level Security (RLS) and user isolation policy
ALTER TABLE trades ENABLE ROW LEVEL SECURITY;
CREATE POLICY user_isolation_trades ON trades USING (user_id = current_setting('app.current_user')::int);
ALTER TABLE portfolio_snapshots ENABLE ROW LEVEL SECURITY;
CREATE POLICY user_isolation_snapshots ON portfolio_snapshots USING (user_id = current_setting('app.current_user')::int);
ALTER TABLE alerts ENABLE ROW LEVEL SECURITY;
CREATE POLICY user_isolation_alerts ON alerts USING (user_id = current_setting('app.current_user')::int);
ALTER TABLE settings ENABLE ROW LEVEL SECURITY;
CREATE POLICY user_isolation_settings ON settings USING (user_id = current_setting('app.current_user')::int);
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
CREATE POLICY user_isolation_audit ON audit_logs USING (user_id = current_setting('app.current_user')::int);

-- 4. Add missing indexes for performance
CREATE INDEX IF NOT EXISTS idx_trades_user_id ON trades(user_id);
CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol);
CREATE INDEX IF NOT EXISTS idx_trades_timestamp ON trades(timestamp);
CREATE INDEX IF NOT EXISTS idx_news_signals_timestamp ON news_signals(timestamp);

-- 5. Add CHECK constraints for data integrity
ALTER TABLE trades ADD CONSTRAINT action_check CHECK (action IN ('buy', 'sell'));
ALTER TABLE trades ADD CONSTRAINT status_check CHECK (status IN ('pending', 'filled', 'cancelled', 'rejected'));

-- 6. Enforce NOT NULL and foreign key constraints
ALTER TABLE trades ALTER COLUMN user_id SET NOT NULL;
-- Uncomment and adjust if you have a users table:
-- ALTER TABLE trades ADD CONSTRAINT fk_user FOREIGN KEY (user_id) REFERENCES users(id);

-- 7. Audit logging trigger example (populate audit_logs on INSERT/UPDATE/DELETE)
-- This is a template; adjust column names/types as needed
CREATE OR REPLACE FUNCTION log_audit() RETURNS trigger AS $$
BEGIN
  INSERT INTO audit_logs (user_id, action, message, timestamp)
  VALUES (NEW.user_id, TG_OP, TG_TABLE_NAME || ' ' || TG_OP, now());
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_trades ON trades;
CREATE TRIGGER trg_audit_trades
AFTER INSERT OR UPDATE OR DELETE ON trades
FOR EACH ROW EXECUTE FUNCTION log_audit();

-- Repeat for other tables as needed

-- 8. (Optional) Set connection timeout and SSL in application DSN
-- Example: postgresql://user:password@host:5432/dbname?sslmode=require&connect_timeout=10

-- 9. (Optional) Data encryption at rest and regular backups: configure in PostgreSQL server settings

-- End of migration script
