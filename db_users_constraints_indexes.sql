-- 1. Create users table with hashed passwords
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT now(),
    is_active BOOLEAN DEFAULT TRUE
);

-- 2. Add foreign key constraints
ALTER TABLE trades ADD CONSTRAINT fk_trades_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
ALTER TABLE alerts ADD CONSTRAINT fk_alerts_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
ALTER TABLE portfolio_snapshots ADD CONSTRAINT fk_snapshots_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
ALTER TABLE settings ADD CONSTRAINT fk_settings_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
ALTER TABLE audit_logs ADD CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

-- 3. Fix audit trigger to populate details column
-- Assumes audit_logs(details TEXT) exists
DROP FUNCTION IF EXISTS log_audit();
CREATE OR REPLACE FUNCTION log_audit() RETURNS trigger AS $$
BEGIN
  INSERT INTO audit_logs (user_id, action, message, details, timestamp)
  VALUES (
    NEW.user_id,
    TG_OP,
    TG_TABLE_NAME || ' ' || TG_OP,
    row_to_json(NEW)::text,
    now()
  );
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 4. Add compound indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_trades_user_symbol_time ON trades(user_id, symbol, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_user_time ON alerts(user_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_snapshots_user_time ON portfolio_snapshots(user_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_settings_user_key ON settings(user_id, key);
