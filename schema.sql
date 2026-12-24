CREATE TABLE IF NOT EXISTS users (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source text NOT NULL,
    source_id text NOT NULL,
    email text NOT NULL,
    name text NOT NULL,
    UNIQUE (source, source_id)
);

CREATE TABLE IF NOT EXISTS events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    at timestamptz NOT NULL DEFAULT now(),
    user_id integer NOT NULL REFERENCES users ON DELETE CASCADE,
    event text NOT NULL,
    larp text,
    live boolean,
    model text,
    seconds real
);
CREATE INDEX IF NOT EXISTS events_user_at ON events (user_id, at);

CREATE OR REPLACE VIEW generations AS
SELECT e.at, e.user_id, u.name, u.email, e.larp, e.event AS result, e.live, e.model, e.seconds
FROM events e JOIN users u ON u.id = e.user_id
WHERE e.event IN ('larp_made', 'larp_refused', 'larp_failed')
ORDER BY e.at DESC;

REVOKE ALL ON users, events, generations FROM larpcam_app;
GRANT INSERT, DELETE, SELECT (id, source, source_id), UPDATE (email, name) ON users TO larpcam_app;
GRANT INSERT, SELECT (user_id, at, event, live) ON events TO larpcam_app;
