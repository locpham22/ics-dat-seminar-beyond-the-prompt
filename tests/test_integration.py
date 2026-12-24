"""Run with TEST_DATABASE=1 against initialized demo PostgreSQL."""
import os
from decimal import Decimal

import psycopg
import pytest

from lab.database import Database
from lab.runtime import run_agent
from lab.scenarios import SCENARIOS

pytestmark = pytest.mark.skipif(os.getenv("TEST_DATABASE") != "1", reason="Requires demo PostgreSQL")


@pytest.mark.parametrize("scenario,expected", [
    ("november", 140), ("october", 27), ("december", 60), ("empty", 0)
])
def test_verified_postgres(scenario, expected):
    db = Database()
    run = run_agent(SCENARIOS[scenario], "D", "replay", db, save=False)
    assert run.status == "VERIFIED", run.events
    assert Decimal(run.value) == expected
    assert Decimal(run.evidence["reference"]) == expected


def test_actual_sql_baseline():
    run = run_agent(SCENARIOS["november"], "A", "replay", Database(), save=False)
    assert run.status == "UNVERIFIED"
    assert Decimal(run.value) == 260


@pytest.mark.parametrize("scenario,status", [
    ("write", "BLOCKED"), ("restricted", "BLOCKED"), ("timeout", "FAILED"), ("exhausted", "FAILED")
])
def test_failures_postgres(scenario, status):
    run = run_agent(SCENARIOS[scenario], "D", "replay", Database(), save=False)
    assert run.status == status
    assert run.value is None


def test_db_role_cannot_write_or_read_restricted():
    for query in ["UPDATE demo.orders SET amount=0", "SELECT * FROM demo.internal_notes"]:
        with pytest.raises(psycopg.Error):
            with psycopg.connect("") as conn:
                # Turn off session read-only to test grants independently.
                conn.execute("SET TRANSACTION READ WRITE")
                conn.execute(query)


def test_streamlit_playground(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    monkeypatch.setenv("LLM_MODE", "replay")
    app = AppTest.from_file("app.py", default_timeout=20).run()
    assert not app.exception
    app.button[0].click().run()
    assert not app.exception
    assert any(metric.label == "Kết quả" and Decimal(metric.value) == 140 for metric in app.metric)


def test_evaluation_matrix(tmp_path, monkeypatch):
    from lab.evaluation import evaluate
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    results = evaluate(Database(), list(SCENARIOS), list("ABCD"))
    assert len(results) == 32
    assert all(row["pass"] for row in results if row["mode"] == "D")
    assert sum(row["pass"] for row in results) == 25
