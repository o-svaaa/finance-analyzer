CREATE TABLE IF NOT EXISTS users (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text NOT NULL UNIQUE,
    password_hash text NOT NULL,
    initial_balance numeric(14,2) NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    digest text PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS categories (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE,
    owner_id bigint REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS transactions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id bigint NOT NULL REFERENCES categories(id),
    kind text NOT NULL CHECK (kind IN ('income', 'expense')),
    amount numeric(14,2) NOT NULL CHECK (amount > 0),
    operation_date date NOT NULL,
    description text NOT NULL CHECK (char_length(description) BETWEEN 1 AND 200)
);
CREATE INDEX IF NOT EXISTS transactions_user_date ON transactions(user_id, operation_date DESC, id DESC);
