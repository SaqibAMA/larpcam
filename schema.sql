CREATE TABLE IF NOT EXISTS users (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source text NOT NULL,
    source_id text NOT NULL,
    email text NOT NULL,
    name text NOT NULL,
    first_seen timestamptz NOT NULL DEFAULT now(),
    last_seen timestamptz NOT NULL DEFAULT now(),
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
WHERE e.larp IS NOT NULL
ORDER BY e.at DESC;

CREATE OR REPLACE VIEW user_stats AS
SELECT u.id, u.name, u.email, u.source, u.first_seen, u.last_seen,
    count(*) FILTER (WHERE e.event = 'sign_in') AS sign_ins,
    count(*) FILTER (WHERE e.event = 'larp_made' AND e.live) AS larps_made,
    count(*) FILTER (WHERE e.event IN ('larp_refused', 'larp_failed') AND e.live) AS larps_not_made,
    mode() WITHIN GROUP (ORDER BY e.larp) FILTER (WHERE e.event = 'larp_made') AS favourite_larp
FROM users u LEFT JOIN events e ON e.user_id = u.id
GROUP BY u.id
ORDER BY u.last_seen DESC;

REVOKE ALL ON users, events, generations, user_stats FROM larpcam_app;
GRANT INSERT, DELETE, SELECT (id, source, source_id, last_seen), UPDATE (email, name, last_seen) ON users TO larpcam_app;
GRANT INSERT ON events TO larpcam_app;
