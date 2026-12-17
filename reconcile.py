import argparse
import csv
import os
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parent


def setup(db):
    db.execute((ROOT / "schema.sql").read_text())
    db.execute("""INSERT INTO ledger VALUES ('A',250),('B',800),('C',100),('D',500)
                  ON CONFLICT DO NOTHING""")


def load(db, stream):
    reader = csv.DictReader(stream)
    if reader.fieldnames != ["entry_id", "cents", "reverses"]:
        raise ValueError("wrong columns")
    with db.transaction():
        db.execute("CREATE TEMP TABLE stage (entry_id text, cents bigint, reverses text) ON COMMIT DROP")
        count = 0
        with db.cursor().copy("COPY stage FROM STDIN") as copy:
            for row in reader:
                if None in row or not row["entry_id"].strip() or row["reverses"] is None:
                    raise ValueError(f"bad row {reader.line_num}")
                try:
                    cents = int(row["cents"])
                except ValueError as exc:
                    raise ValueError(f"bad row {reader.line_num}: cents must be an integer") from exc
                copy.write_row((row["entry_id"].strip(), cents, row["reverses"].strip() or None))
                count += 1

        # Добавляем все строки одним оператором: отмена может идти раньше исходной записи.
        added = db.execute("""INSERT INTO bank SELECT DISTINCT * FROM stage
                              ON CONFLICT (entry_id) DO NOTHING""").rowcount
        if db.execute("""SELECT 1 FROM stage s JOIN bank b USING (entry_id)
                          WHERE (s.cents,s.reverses) IS DISTINCT FROM (b.cents,b.reverses)
                          LIMIT 1""").fetchone():
            raise ValueError("entry changed on replay")
        if db.execute("""SELECT 1 FROM stage r JOIN bank b ON b.entry_id=r.reverses
                          WHERE b.cents <> -r.cents OR b.reverses IS NOT NULL
                          LIMIT 1""").fetchone():
            raise ValueError("expected full reversal")
        db.execute("DROP TABLE pg_temp.stage")
        return {"inserted": added, "duplicates": count - added}


def run(file):
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        setup(db)
        with file.open(encoding="utf-8", newline="") as stream:
            print(load(db, stream))
        for row in db.execute("SELECT * FROM reconciliation ORDER BY reference"):
            print(*row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    run(parser.parse_args().file)
