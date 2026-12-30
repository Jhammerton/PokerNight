CREATE TABLE hand_reviews (
    id uuid PRIMARY KEY,
    owner text NOT NULL,
    created timestamptz NOT NULL DEFAULT now(),
    fingerprint text NOT NULL,
    session_id uuid REFERENCES sessions,
    hand_number integer,
    record jsonb NOT NULL,
    analysis jsonb NOT NULL,
    UNIQUE (owner, fingerprint),
    CHECK ((session_id IS NULL) = (hand_number IS NULL))
);
CREATE INDEX reviews_by_owner ON hand_reviews(owner, created DESC);
