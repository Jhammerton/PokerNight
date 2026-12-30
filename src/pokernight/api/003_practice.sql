CREATE TABLE practice (
    owner text NOT NULL,
    opponent text NOT NULL,
    revision bigint NOT NULL DEFAULT 0,
    hands bigint NOT NULL DEFAULT 0,
    wins bigint NOT NULL DEFAULT 0,
    net bigint NOT NULL DEFAULT 0,
    button integer NOT NULL DEFAULT 0,
    deck text NOT NULL,
    actions jsonb NOT NULL DEFAULT '[]',
    PRIMARY KEY (owner, opponent)
);
