import os
from io import StringIO
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from reconcile import ROOT, load, setup


@pytest.fixture
def db():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        schema = sql.Identifier("test_" + uuid4().hex)
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        conn.execute(sql.SQL("SET LOCAL search_path TO {}").format(schema))
        setup(conn)
        yield conn
        conn.rollback()


def batch(text):
    return StringIO("entry_id,cents,reverses\n" + text)


def test_replay(db):
    with (ROOT / "statement.csv").open() as stream:
        assert load(db, stream) == {"inserted": 5, "duplicates": 1}
        stream.seek(0)
        assert load(db, stream) == {"inserted": 0, "duplicates": 6}
    assert dict(db.execute("SELECT reference,status FROM reconciliation")) == {
        "A": "matched", "B": "mismatch", "C": "reversed", "D": "ledger_only", "E": "bank_only"
    }


@pytest.mark.parametrize("rows", ["A,3,\nA,5,", "A,4,\nR,-3,A"])
def test_atomic_failure(db, rows):
    with pytest.raises(ValueError):
        load(db, batch(rows))
    assert db.execute("SELECT count(*) FROM bank").fetchone()[0] == 0


def test_bad_amount_reports_csv_line_and_rolls_back(db):
    with pytest.raises(ValueError, match=r"^bad row 3: cents must be an integer$"):
        load(db, batch("A,250,\nB,bad,"))
    assert db.execute("SELECT count(*) FROM bank").fetchone()[0] == 0


def test_reversal_first(db):
    load(db, batch("R,-250,A\nA,250,"))
    assert db.execute("SELECT status FROM reconciliation WHERE reference='A'").fetchone()[0] == "reversed"
