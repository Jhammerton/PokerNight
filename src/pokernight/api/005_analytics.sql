CREATE TABLE practice_results (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner text NOT NULL,
    opponent text NOT NULL,
    hand_number bigint NOT NULL,
    completed timestamptz NOT NULL DEFAULT clock_timestamp(),
    button boolean NOT NULL,
    gain integer NOT NULL,
    vpip boolean NOT NULL,
    pfr boolean NOT NULL,
    showdown boolean NOT NULL,
    FOREIGN KEY (owner, opponent) REFERENCES practice(owner, opponent),
    UNIQUE (owner, opponent, hand_number)
);
