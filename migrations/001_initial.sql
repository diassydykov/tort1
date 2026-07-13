-- Tórt initial schema
CREATE TABLE IF NOT EXISTS app_users (
    id SERIAL PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    pass_hash TEXT NOT NULL,
    name TEXT,
    plan TEXT DEFAULT 'free',
    usage_count INT DEFAULT 0,
    usage_period TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app_worksheets (
    id SERIAL PRIMARY KEY,
    user_id INT REFERENCES app_users(id) ON DELETE CASCADE,
    title TEXT,
    content TEXT,
    meta TEXT,
    created_at TIMESTAMP DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app_sessions (
    token TEXT PRIMARY KEY,
    user_id INT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
    created_at TIMESTAMP DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_worksheets_user_id ON app_worksheets(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON app_sessions(user_id);
