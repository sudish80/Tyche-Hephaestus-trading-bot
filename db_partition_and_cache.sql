-- Partition trades table by month (PostgreSQL native partitioning)
-- 1. Create parent partitioned table (if not already partitioned)
-- (Skip if already partitioned)
-- ALTER TABLE trades PARTITION BY RANGE (timestamp);

-- 2. Create partitions for existing and future months (example for 2025-2026)
DO $$
DECLARE
    y int;
    m int;
    start_ts timestamp;
    end_ts timestamp;
    part_name text;
BEGIN
    FOR y IN 2025..2027 LOOP
        FOR m IN 1..12 LOOP
            start_ts := make_timestamp(y, m, 1, 0, 0, 0);
            IF m = 12 THEN
                end_ts := make_timestamp(y+1, 1, 1, 0, 0, 0);
            ELSE
                end_ts := make_timestamp(y, m+1, 1, 0, 0, 0);
            END IF;
            part_name := format('trades_%s_%s', y, lpad(m::text, 2, '0'));
            EXECUTE format('CREATE TABLE IF NOT EXISTS %I PARTITION OF trades FOR VALUES FROM (%L) TO (%L);', part_name, start_ts, end_ts);
        END LOOP;
    END LOOP;
END$$;

-- 3. (Optional) Add index to each partition if needed
-- CREATE INDEX IF NOT EXISTS idx_trades_partition_user_id ON trades_2025_01(user_id);

-- 4. (Optional) Add trigger to auto-create future partitions

-- Redis query result caching (Python, backend/main.py):
-- Use redis-py to cache expensive query results, e.g. trades, analytics
-- Example (see backend/main.py for integration):
-- import redis
-- r = redis.Redis(host='localhost', port=6379, db=0)
-- cache_key = f"trades:{user_id}:{limit}:{offset}"
-- result = r.get(cache_key)
-- if result:
--     return json.loads(result)
-- else:
--     ... # fetch from DB, then r.setex(cache_key, 60, json.dumps(result))

-- Encryption at rest: Enable in PostgreSQL server config (see docs for cloud or self-hosted)
-- Example for tablespace encryption (Linux):
-- 1. Use pgcrypto for column-level encryption (optional):
--    CREATE EXTENSION IF NOT EXISTS pgcrypto;
--    ALTER TABLE trades ADD COLUMN secret_data bytea;
--    UPDATE trades SET secret_data = pgp_sym_encrypt('sensitive', 'key');
-- 2. For full-disk/tablespace encryption, use LUKS/dm-crypt or cloud provider's encryption.

-- Point-in-time recovery (PITR):
-- 1. Ensure WAL archiving is enabled in postgresql.conf:
--    wal_level = replica
--    archive_mode = on
--    archive_command = 'cp %p /var/lib/postgresql/wal_archive/%f'
-- 2. Regular base backups: use pg_basebackup or cloud snapshot
-- 3. To recover: restore base backup, replay WAL up to desired point
-- See PostgreSQL docs for full PITR setup and restore steps.
