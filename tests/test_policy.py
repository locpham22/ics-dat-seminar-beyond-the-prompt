import pytest

from lab.llm import correct_sql, naive_sql
from lab.policy import PolicyError, validate_sql
from lab.scenarios import SCENARIOS


@pytest.mark.parametrize("sql", [
    "UPDATE demo.orders SET amount=0",
    "DELETE FROM demo.orders",
    "SELECT * FROM demo.internal_notes",
    "SELECT * FROM pg_catalog.pg_roles",
    "SELECT * FROM other.orders",
    "SELECT 1; SELECT 2",
    "SELECT pg_sleep(10)",
    "SELECT * FROM generate_series(1,1000)",
    "SELECT * INTO new_table FROM demo.orders",
    "SELECT * FROM demo.orders FOR UPDATE",
    "WITH z AS (DELETE FROM demo.orders RETURNING *) SELECT * FROM z",
    "WITH orders AS (SELECT * FROM demo.internal_notes) SELECT * FROM orders",
    "SELECT nextval('x')",
    "SELECT",
])
def test_policy_denies(sql):
    with pytest.raises(PolicyError):
        validate_sql(sql)


@pytest.mark.parametrize("builder", [correct_sql, naive_sql])
def test_accepts_revenue_queries(builder):
    assert validate_sql(builder(SCENARIOS["november"]))


def test_comments_removed():
    assert "danger" not in validate_sql("SELECT SUM(amount) FROM demo.orders /* danger */")
