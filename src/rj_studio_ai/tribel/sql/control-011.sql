-- One observation per minute. Two checks within one minute cannot hide a failure.
CREATE TABLE observed_minutes (
    minute bigint PRIMARY KEY CHECK(minute>=0),
    web boolean NOT NULL,
    hooks boolean NOT NULL
);
