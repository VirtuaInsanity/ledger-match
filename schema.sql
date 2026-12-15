CREATE TABLE IF NOT EXISTS ledger (
    entry_id text PRIMARY KEY,
    cents bigint NOT NULL CHECK (cents > 0)
);
CREATE TABLE IF NOT EXISTS bank (
    entry_id text PRIMARY KEY,
    cents bigint NOT NULL,
    reverses text UNIQUE REFERENCES bank(entry_id),
    CHECK ((reverses IS NULL AND cents > 0) OR (reverses IS NOT NULL AND cents < 0))
);
CREATE OR REPLACE VIEW reconciliation AS
SELECT coalesce(l.entry_id, b.entry_id) AS reference,
       l.cents AS expected, b.cents AS posted,
       CASE WHEN r.entry_id IS NOT NULL THEN 'reversed'
            WHEN b.entry_id IS NULL THEN 'ledger_only'
            WHEN l.entry_id IS NULL THEN 'bank_only'
            WHEN l.cents <> b.cents THEN 'mismatch'
            ELSE 'matched' END AS status
FROM ledger l
FULL JOIN (SELECT * FROM bank WHERE reverses IS NULL) b USING (entry_id)
LEFT JOIN bank r ON r.reverses = b.entry_id;
