CREATE TABLE IF NOT EXISTS account_roles (
    user_id uuid PRIMARY KEY,
    role text NOT NULL CHECK (role IN ('farmer', 'analyst', 'admin'))
);
ALTER TABLE account_roles ENABLE ROW LEVEL SECURITY;
