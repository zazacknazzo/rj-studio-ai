CREATE TABLE rehearsals(
 id text PRIMARY KEY, actor text NOT NULL, revision int NOT NULL, policy text NOT NULL,
 fingerprint text NOT NULL, outcome text NOT NULL,
 at timestamptz NOT NULL DEFAULT now(), approved_at timestamptz
);
