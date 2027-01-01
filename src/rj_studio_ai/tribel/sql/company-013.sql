-- Immutable evidence and restrictions imported with the company's cold calendar.
CREATE TABLE inherited_calendar (
    actor text PRIMARY KEY
);
CREATE TABLE inherited_revocations (
    digest text PRIMARY KEY
);
CREATE TABLE inherited_receipts (
    digest text PRIMARY KEY
);
CREATE TABLE origin_proof (
    singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
    source text NOT NULL, line text NOT NULL, channel text NOT NULL,
    evidence jsonb NOT NULL
);
