CREATE TABLE IF NOT EXISTS audit (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    at timestamptz NOT NULL DEFAULT now(),
    event text NOT NULL,
    user_id text NOT NULL,
    name text NOT NULL,
    email text NOT NULL,
    larp text,
    live boolean
);
CREATE INDEX IF NOT EXISTS audit_at ON audit (at);
REVOKE ALL ON audit FROM larpcam_app;
GRANT INSERT, DELETE, SELECT (at) ON audit TO larpcam_app;
