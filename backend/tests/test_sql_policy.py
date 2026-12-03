import sqlite3
from dataclasses import replace

import pytest

from backend.app.errors import AgentError
from backend.app.sql_policy import execute_readonly, validate_select


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "sales.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE sales(region TEXT, amount REAL)")
        connection.executemany("INSERT INTO sales VALUES (?, ?)", [("North", 10.5), ("South", 8.0)])
        connection.execute("CREATE TABLE private_data(secret TEXT)")
        connection.execute("INSERT INTO private_data VALUES ('hidden')")
    return path


def test_select_and_with_query_parse(database):
    assert "SELECT" in validate_select("select region, sum(amount) from sales group by region", {"sales"})
    assert "WITH" in validate_select("with picked as (select region from sales) select * from picked", {"sales"})


@pytest.mark.parametrize("sql", [
    "DELETE FROM sales",
    "UPDATE sales SET amount=0",
    "DROP TABLE sales",
    "SELECT * FROM sales; DELETE FROM sales",
    "SELECT * FROM private_data",
    "ATTACH DATABASE '/tmp/other.db' AS other",
    "PRAGMA table_info(sales)",
])
def test_rejects_non_readonly_or_out_of_dataset_sql(sql):
    with pytest.raises(AgentError):
        validate_select(sql, {"sales"})


def test_executes_query_with_readonly_access_and_result(database, test_settings):
    result = execute_readonly("SELECT region, amount FROM sales ORDER BY amount DESC", database, {"sales"}, test_settings)
    assert result["rows"] == [{"region": "North", "amount": 10.5}, {"region": "South", "amount": 8.0}]
    assert result["truncated"] is False


def test_sql_cannot_read_other_table(database, test_settings):
    with pytest.raises(AgentError):
        execute_readonly("SELECT secret FROM private_data", database, {"sales"}, test_settings)


def test_query_result_is_capped(database, test_settings):
    config = replace(test_settings, max_result_rows=1)
    result = execute_readonly("SELECT region, amount FROM sales", database, {"sales"}, config)
    assert len(result["rows"]) == 1
    assert result["truncated"] is True


def test_recursive_query_obeys_execution_deadline(database, test_settings):
    from dataclasses import replace
    config = replace(test_settings, query_timeout_ms=1)
    sql = "WITH RECURSIVE counter(x) AS (VALUES(1) UNION ALL SELECT x+1 FROM counter) SELECT max(x) FROM counter"
    with pytest.raises(AgentError) as caught:
        execute_readonly(sql, database, {"sales"}, config)
    assert caught.value.detail["code"] == "query_timeout"


def test_database_remains_unchanged_after_query_attempts(database, test_settings):
    before = database.read_bytes()
    try:
        execute_readonly("DELETE FROM sales", database, {"sales"}, test_settings)
    except AgentError:
        pass
    assert database.read_bytes() == before
