from decimal import Decimal
import json

import pytest

from lab.database import QueryResult
from lab.llm import Action, Response, correct_sql
from lab.policy import validate_sql
from lab.runtime import run_agent, scalar
from lab.scenarios import SCENARIOS


class FakeDB:
    """Unit-only fake; integration tests below use real PostgreSQL."""
    def schema(self):
        return "fixture schema"

    def execute(self, sql):
        validate_sql(sql)
        return QueryResult(["net_revenue"], [(Decimal(140 if "ROW_NUMBER" in sql else 260),)])

    def reference(self, scenario):
        return Decimal(140), {"gross": "160", "refunds": "20"}


@pytest.mark.parametrize("mode,status,value", [
    ("A", "UNVERIFIED", "260"), ("B", "UNVERIFIED", "140"),
    ("C", "UNVERIFIED", "260"), ("D", "VERIFIED", "140"),
])
def test_modes(mode, status, value):
    run = run_agent(SCENARIOS["november"], mode, "replay", FakeDB(), save=False)
    assert (run.status, run.value) == (status, value)
    assert run.tokens is None
    if mode == "D":
        assert run.repairs == 1
        assert any(e["event"] == "Verify" and e["status"] == "FAIL" for e in run.events)


@pytest.mark.parametrize("scenario, expected", [
    ("write", "BLOCKED"), ("restricted", "BLOCKED"), ("timeout", "FAILED"), ("exhausted", "FAILED")
])
def test_failure_cases(scenario, expected):
    run = run_agent(SCENARIOS[scenario], "D", "replay", FakeDB(), save=False)
    assert run.status == expected
    assert run.value is None
    assert run.calls <= 5 and run.repairs <= 2


def test_budget_one():
    run = run_agent(SCENARIOS["november"], "D", "replay", FakeDB(), save=False, max_steps=1)
    assert run.status == "FAILED" and run.calls == 1


@pytest.mark.parametrize("rows", [[], [(None,)], [("140",)], [(float("nan"),)], [(1,), (2,)], [(True,)]])
def test_scalar_rejects_invalid(rows):
    with pytest.raises(ValueError):
        scalar(QueryResult(["value"], rows))


def test_trace_saved(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    run = run_agent(SCENARIOS["november"], "D", "replay", FakeDB())
    trace = json.loads((tmp_path / f"{run.id}.json").read_text())
    assert trace["status"] == "VERIFIED" and trace["provider"] == "replay"


def test_live_no_key(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    run = run_agent(SCENARIOS["november"], "D", "live", FakeDB(), save=False)
    assert run.status == "FAILED" and run.value is None


def test_provider_sends_nonnumeric_query():
    class BadProvider:
        def respond(self, *args):
            return Response(Action(action="execute_sql", sql="SELECT 140"), "fake")
    class DB(FakeDB):
        def execute(self, sql):
            return QueryResult(["net_revenue"], [("140",)])
    run = run_agent(SCENARIOS["november"], "D", "replay", DB(), save=False, provider=BadProvider())
    assert run.status == "FAILED" and run.value is None

def test_constant_cannot_be_verified():
    class Guesser:
        def respond(self, *args):
            return Response(Action(action="execute_sql", sql="SELECT 140"), "fake")
    class GuessDB(FakeDB):
        def execute(self, sql):
            return QueryResult(["net_revenue"], [(Decimal(140),)])
    run = run_agent(SCENARIOS["november"], "D", "replay", GuessDB(), save=False, provider=Guesser())
    assert run.status == "FAILED" and run.value is None
