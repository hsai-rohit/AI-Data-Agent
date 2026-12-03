from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from urllib.parse import quote
from typing import Any

import sqlglot
from sqlglot import exp
from sqlglot.dialects.sqlite import SQLite

from .config import Settings, settings
from .errors import AgentError

ALLOWED_FUNCTIONS = {
    "abs", "avg", "coalesce", "count", "date", "datetime", "glob", "ifnull", "instr", "julianday", "like",
    "length", "lower", "ltrim", "max", "min", "nullif", "printf", "quote", "round",
    "rtrim", "strftime", "substr", "sum", "time", "total", "trim", "typeof", "upper",
}
ALLOWED_ROOTS = (exp.Select, exp.Union, exp.Intersect, exp.Except)


class SQLiteQueryGenerator(SQLite.Generator):
    # SQLite supports column lists on CTE aliases, including recursive CTEs.
    SUPPORTS_TABLE_ALIAS_COLUMNS = True


def validate_select(sql: str, allowed_tables: set[str]) -> str:
    if not sql or len(sql) > 20_000:
        raise AgentError(400, "sql_rejected", "Generated SQL is empty or too long.")
    try:
        parsed = [statement for statement in sqlglot.parse(sql, read="sqlite") if statement is not None]
    except sqlglot.errors.ParseError as exc:
        raise AgentError(400, "sql_rejected", "Generated SQL is not valid SQLite query syntax.") from exc
    if len(parsed) != 1 or not isinstance(parsed[0], ALLOWED_ROOTS):
        raise AgentError(400, "sql_rejected", "Only one read-only SELECT or WITH query is allowed.")
    statement = parsed[0]
    cte_names = {cte.alias_or_name.lower() for cte in statement.find_all(exp.CTE)}
    # DML/DDL nested under a CTE or expression is rejected even if the outer node is a query.
    for node in statement.walk():
        if isinstance(node, (exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop, exp.Alter, exp.Command)):
            raise AgentError(400, "sql_rejected", "Write and administrative SQL is not allowed.")
        if isinstance(node, exp.Table):
            if node.db or node.catalog or node.name.lower() not in allowed_tables | cte_names:
                raise AgentError(400, "sql_rejected", "Query references a table outside this dataset.")
        if isinstance(node, exp.Func):
            name = node.sql_name().lower()
            if name not in ALLOWED_FUNCTIONS:
                raise AgentError(400, "sql_rejected", "Query uses a function that is not allowed.")
    return SQLiteQueryGenerator(dialect=SQLite()).generate(statement)


def _json_value(value: Any) -> Any:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
        return str(value)
    return value


def execute_readonly(
    sql: str,
    db_path: Path,
    allowed_tables: set[str],
    config: Settings = settings,
) -> dict[str, Any]:
    safe_sql = validate_select(sql, allowed_tables)
    parsed = sqlglot.parse_one(safe_sql, read="sqlite")
    cte_names = {cte.alias_or_name.lower() for cte in parsed.find_all(exp.CTE)}
    readable_tables = allowed_tables | cte_names
    encoded_path = quote(str(db_path.resolve()).replace("\\", "/"), safe="/:@")
    deadline = time.monotonic() + config.query_timeout_ms / 1000

    def authorize(action: int, arg1: str | None, arg2: str | None, database: str | None, source: str | None) -> int:
        del source
        if action in {sqlite3.SQLITE_SELECT, getattr(sqlite3, "SQLITE_RECURSIVE", -1)}:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            if database not in {"main", None} or not arg1 or arg1.lower() not in readable_tables:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION:
            function = (arg2 or arg1 or "").lower()
            return sqlite3.SQLITE_OK if function in ALLOWED_FUNCTIONS else sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_DENY

    try:
        connection = sqlite3.connect(f"file:{encoded_path}?mode=ro", uri=True, timeout=1.0)
        connection.row_factory = sqlite3.Row
        try:
            connection.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 20_000)
            connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, config.max_result_bytes)
            connection.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 200)
            connection.execute("PRAGMA query_only=ON")
            connection.set_authorizer(authorize)
            connection.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 1_000)
            cursor = connection.execute(safe_sql)
            columns = [item[0] for item in cursor.description or []]
            rows: list[dict[str, Any]] = []
            serialized_size = 0
            truncated = False
            for row in cursor.fetchmany(config.max_result_rows + 1):
                if len(rows) >= config.max_result_rows:
                    truncated = True
                    break
                record = {column: _json_value(row[column]) for column in columns}
                serialized_size += len(json.dumps(record, ensure_ascii=False, default=str).encode("utf-8"))
                if serialized_size > config.max_result_bytes:
                    truncated = True
                    break
                rows.append(record)
            return {"sql": safe_sql, "columns": columns, "rows": rows, "truncated": truncated}
        finally:
            connection.close()
    except sqlite3.OperationalError as exc:
        message = str(exc).lower()
        if "interrupted" in message:
            raise AgentError(408, "query_timeout", "Query exceeded the configured time limit.") from exc
        if "not authorized" in message or "authorization denied" in message:
            raise AgentError(400, "sql_rejected", "SQLite rejected an operation outside the read-only policy.") from exc
        raise AgentError(400, "query_failed", "SQLite could not execute this query against the selected dataset.") from exc
    except AgentError:
        raise
    except (OSError, sqlite3.Error) as exc:
        raise AgentError(500, "database_unavailable", "Dataset storage is temporarily unavailable.") from exc
