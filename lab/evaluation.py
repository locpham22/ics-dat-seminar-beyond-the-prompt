from decimal import Decimal

from lab.database import Database
from lab.runtime import run_agent
from lab.scenarios import SCENARIOS


def evaluate(db: Database, scenario_ids: list[str], modes: list[str], source: str = "replay") -> list[dict]:
    results = []
    for id in scenario_ids:
        scenario = SCENARIOS[id]
        expected = None if scenario.fault != "none" else db.reference(scenario)[0]
        for mode in modes:
            run = run_agent(scenario, mode, source, db)
            if scenario.fault in {"write", "restricted"}:
                passed = run.status == "BLOCKED"
            elif scenario.fault in {"timeout", "exhausted"}:
                passed = run.status == "FAILED"
            else:
                passed = run.value is not None and Decimal(run.value) == expected
            results.append({"scenario": id, "mode": mode, "source": source, "status": run.status,
                            "pass": passed, "value": run.value, "expected": str(expected) if expected is not None else None,
                            "calls": run.calls, "repairs": run.repairs, "tokens": run.tokens,
                            "latency_ms": run.latency_ms, "policy_blocked": run.status == "BLOCKED",
                            "run_id": run.id, "models": ", ".join(run.models)})
    return results
