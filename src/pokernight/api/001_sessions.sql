CREATE TABLE sessions (
    id uuid PRIMARY KEY,
    title text NOT NULL,
    code text NOT NULL UNIQUE,
    creator text NOT NULL,
    create_key uuid NOT NULL,
    initial jsonb NOT NULL,
    created timestamptz NOT NULL DEFAULT now(),
    closed timestamptz,
    revision bigint NOT NULL DEFAULT 0,
    state jsonb NOT NULL,
    UNIQUE (creator, create_key)
);
CREATE TABLE memberships (
    session_id uuid REFERENCES sessions NOT NULL,
    device text NOT NULL,
    id uuid PRIMARY KEY,
    name text NOT NULL,
    role text NOT NULL CHECK (role IN ('host','player','pending','rejected')),
    UNIQUE (session_id, device)
);
CREATE INDEX memberships_device ON memberships(device);
CREATE TABLE ledger_events (
    session_id uuid REFERENCES sessions NOT NULL,
    revision bigint NOT NULL,
    command_id uuid NOT NULL,
    operation jsonb NOT NULL,
    previous_state jsonb NOT NULL,
    summary text NOT NULL,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (session_id, revision),
    UNIQUE (session_id, command_id)
);
CREATE TABLE join_attempts (
    address text PRIMARY KEY,
    bucket timestamptz NOT NULL,
    attempts integer NOT NULL
);
