"""Unit tests for catalog write helpers (mocked DB)."""

from __future__ import annotations

import re
from typing import Any
from unittest.mock import MagicMock

import pytest

from nz_mcp.catalog.write import _run_scalar_count, execute_delete, execute_insert, execute_update
from nz_mcp.config import Profile
from nz_mcp.errors import GuardRejectedError, InvalidInputError, NetezzaError
from nz_mcp.sql_guard import validate as guard_validate

_PROFILE = Profile(
    name="dev",
    host="h",
    port=5480,
    database="DEV",
    user="u",
    mode="write",
)


def _mock_conn(cursor: MagicMock) -> MagicMock:
    """``closing(connection.cursor())`` expects the cursor object directly."""
    conn = MagicMock()
    conn.cursor.return_value = cursor
    return conn


def test_execute_insert_empty_rows() -> None:
    with pytest.raises(InvalidInputError):
        execute_insert(_PROFILE, "DEV", "PUBLIC", "T", [])


def test_execute_insert_too_many_rows() -> None:
    rows = [{"A": 1} for _ in range(501)]
    with pytest.raises(InvalidInputError):
        execute_insert(_PROFILE, "DEV", "PUBLIC", "T", rows)


def test_execute_insert_row_key_mismatch() -> None:
    with pytest.raises(InvalidInputError):
        execute_insert(
            _PROFILE,
            "DEV",
            "PUBLIC",
            "T",
            [{"A": 1}, {"A": 1, "B": 2}],
        )


def test_execute_insert_batch_error_path(monkeypatch: pytest.MonkeyPatch) -> None:
    cursor = MagicMock()
    conn = _mock_conn(cursor)
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    monkeypatch.setattr("nz_mcp.catalog.write.open_connection", lambda *_a, **_k: conn)
    rows = [{"A": 1, "B": 2}]
    out = execute_insert(
        _PROFILE,
        "DEV",
        "PUBLIC",
        "TAB",
        rows,
        dry_run=False,
        confirm=True,
    )
    assert out["inserted"] == 1
    assert out["dry_run"] is False
    cursor.execute.assert_called_once()
    assert "INSERT INTO PUBLIC.TAB" in cursor.execute.call_args[0][0]


def test_execute_update_dry_run_count(monkeypatch: pytest.MonkeyPatch) -> None:
    cursor = MagicMock()
    cursor.fetchone.return_value = (5,)
    conn = _mock_conn(cursor)
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    monkeypatch.setattr("nz_mcp.catalog.write.open_connection", lambda *_a, **_k: conn)
    out = execute_update(
        _PROFILE,
        "DEV",
        "PUBLIC",
        "TAB",
        {"X": 1},
        "ID = 1",
        dry_run=True,
        confirm=False,
    )
    assert out["dry_run"] is True
    assert out["would_update"] == 5
    assert "COUNT" in cursor.execute.call_args[0][0]


def test_execute_update_confirm_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    with pytest.raises(InvalidInputError) as ei:
        execute_update(
            _PROFILE,
            "DEV",
            "PUBLIC",
            "TAB",
            {"X": 1},
            "ID = 1",
            dry_run=False,
            confirm=False,
        )
    assert ei.value.code == "CONFIRM_REQUIRED"


def test_execute_delete_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    cursor = MagicMock()
    cursor.fetchone.return_value = (3,)
    conn = _mock_conn(cursor)
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    monkeypatch.setattr("nz_mcp.catalog.write.open_connection", lambda *_a, **_k: conn)
    out = execute_delete(
        _PROFILE,
        "DEV",
        "PUBLIC",
        "TAB",
        "ID = 1",
        dry_run=True,
        confirm=False,
    )
    assert out["would_delete"] == 3


@pytest.mark.parametrize("operation", ["execute_update", "execute_delete"])
def test_dry_run_count_error_preserves_operation(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    cursor = MagicMock()
    cursor.execute.side_effect = OSError("count failed")
    conn = _mock_conn(cursor)
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    monkeypatch.setattr("nz_mcp.catalog.write.open_connection", lambda *_a, **_k: conn)

    with pytest.raises(NetezzaError) as exc:
        if operation == "execute_update":
            execute_update(
                _PROFILE, "DEV", "PUBLIC", "TAB", {"X": 1}, "ID = 1", dry_run=True, confirm=False
            )
        else:
            execute_delete(_PROFILE, "DEV", "PUBLIC", "TAB", "ID = 1", dry_run=True, confirm=False)

    cursor.execute.assert_called_once()
    assert cursor.execute.call_args.args[0].startswith("SELECT COUNT")
    assert exc.value.context["operation"] == operation
    conn.close.assert_called_once()


def test_database_mismatch() -> None:
    with pytest.raises(InvalidInputError):
        execute_insert(
            _PROFILE,
            "OTHER",
            "PUBLIC",
            "T",
            [{"A": 1}],
        )


def test_guard_rejects_update_without_where() -> None:
    with pytest.raises(GuardRejectedError) as ge:
        guard_validate("UPDATE PUBLIC.T SET X=1", mode="write")
    assert ge.value.code == "UPDATE_REQUIRES_WHERE"


def test_guard_rejects_delete_without_where() -> None:
    with pytest.raises(GuardRejectedError) as ge:
        guard_validate("DELETE FROM PUBLIC.T", mode="write")
    assert ge.value.code == "DELETE_REQUIRES_WHERE"


def test_execute_update_real_execute(monkeypatch: pytest.MonkeyPatch) -> None:
    cursor = MagicMock()
    cursor.rowcount = 7
    conn = _mock_conn(cursor)
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    monkeypatch.setattr("nz_mcp.catalog.write.open_connection", lambda *_a, **_k: conn)
    out = execute_update(
        _PROFILE,
        "DEV",
        "PUBLIC",
        "TAB",
        {"X": 1},
        "ID = 1",
        dry_run=False,
        confirm=True,
    )
    assert out["dry_run"] is False
    assert out["updated"] == 7


def test_execute_delete_real_execute(monkeypatch: pytest.MonkeyPatch) -> None:
    cursor = MagicMock()
    cursor.rowcount = 2
    conn = _mock_conn(cursor)
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    monkeypatch.setattr("nz_mcp.catalog.write.open_connection", lambda *_a, **_k: conn)
    out = execute_delete(
        _PROFILE,
        "DEV",
        "PUBLIC",
        "TAB",
        "ID = 1",
        dry_run=False,
        confirm=True,
    )
    assert out["dry_run"] is False
    assert out["deleted"] == 2


def test_run_scalar_count_dict_row(monkeypatch: pytest.MonkeyPatch) -> None:
    cursor = MagicMock()
    cursor.fetchone.return_value = {"C": 42}
    conn = _mock_conn(cursor)
    monkeypatch.setattr("nz_mcp.catalog.write.open_connection", lambda *_a, **_k: conn)
    n = _run_scalar_count(_PROFILE, "pw", "SELECT 1", (), operation="execute_update")
    assert n == 42


def test_execute_insert_sends_one_statement_for_all_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Issue #134: there is no per-row retry loop left; one INSERT carries every row."""
    cursor = MagicMock()
    conn = _mock_conn(cursor)
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    monkeypatch.setattr("nz_mcp.catalog.write.open_connection", lambda *_a, **_k: conn)

    out = execute_insert(
        _PROFILE,
        "DEV",
        "PUBLIC",
        "TAB",
        [{"A": 1}, {"A": 2}],
        dry_run=False,
        confirm=True,
    )
    assert out["inserted"] == 2
    assert cursor.execute.call_count == 1


class _NetezzaLikeCursor:
    """Fake cursor that rejects multi-row VALUES lists, like real Netezza does.

    Real Netezza fails an ``INSERT ... VALUES (..),(..)`` with
    "Multiple-row VALUES lists are not supported". A permissive ``MagicMock``
    hides that, so this strict cursor pins the regression for issue #133.
    """

    _MULTI_ROW_VALUES = re.compile(r"VALUES\s*\([^)]*\)\s*,\s*\(", re.IGNORECASE)

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...] | None]] = []
        self.rowcount = 0

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> None:
        if self._MULTI_ROW_VALUES.search(sql):
            msg = "ERROR: Multiple-row VALUES lists are not supported"
            raise OSError(msg)
        self.calls.append((sql, params))

    def close(self) -> None:
        pass


def test_execute_insert_multirow_uses_union_all_not_values_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Issue #133: multi-row insert must be a single atomic UNION ALL statement.

    A multi-row ``VALUES (..),(..)`` would raise against the Netezza-like cursor.
    """
    cursor = _NetezzaLikeCursor()
    conn = MagicMock()
    conn.cursor.return_value = cursor
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    monkeypatch.setattr("nz_mcp.catalog.write.open_connection", lambda *_a, **_k: conn)

    rows = [{"A": 1, "B": 2}, {"A": 3, "B": 4}, {"A": 5, "B": 6}]
    out = execute_insert(
        _PROFILE,
        "DEV",
        "PUBLIC",
        "TAB",
        rows,
        dry_run=False,
        confirm=True,
    )

    assert out["inserted"] == 3
    # One atomic statement, not one execute per row.
    assert len(cursor.calls) == 1
    sql, params = cursor.calls[0]
    assert "INSERT INTO PUBLIC.TAB" in sql
    assert "UNION ALL" in sql.upper()
    assert _NetezzaLikeCursor._MULTI_ROW_VALUES.search(sql) is None
    # Params stay parameterized and flattened in row order (cols sorted: A, B).
    assert params == (1, 2, 3, 4, 5, 6)


def test_execute_insert_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    out = execute_insert(
        _PROFILE,
        "DEV",
        "PUBLIC",
        "TAB",
        [{"A": 1}],
        dry_run=True,
        confirm=False,
    )
    assert out["dry_run"] is True
    assert out["would_insert"] == 1
    assert out["inserted"] == 0


def test_execute_insert_confirm_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    with pytest.raises(InvalidInputError) as ei:
        execute_insert(
            _PROFILE,
            "DEV",
            "PUBLIC",
            "TAB",
            [{"A": 1}],
            dry_run=False,
            confirm=False,
        )
    assert ei.value.code == "CONFIRM_REQUIRED"


def test_execute_update_rejects_always_true_where(monkeypatch: pytest.MonkeyPatch) -> None:
    """An always-true WHERE must not reach the driver (issue #140)."""
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    with pytest.raises(GuardRejectedError) as ge:
        execute_update(
            _PROFILE,
            "DEV",
            "PUBLIC",
            "TAB",
            {"X": 1},
            "1 = 1",
            dry_run=False,
            confirm=True,
        )
    assert ge.value.code == "WHERE_ALWAYS_TRUE"


def test_execute_delete_rejects_always_true_where(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    with pytest.raises(GuardRejectedError) as ge:
        execute_delete(
            _PROFILE,
            "DEV",
            "PUBLIC",
            "TAB",
            "ID = 5 OR TRUE",
            dry_run=False,
            confirm=True,
        )
    assert ge.value.code == "WHERE_ALWAYS_TRUE"


def test_execute_delete_full_table_runs_when_confirmed(monkeypatch: pytest.MonkeyPatch) -> None:
    """The caller can still wipe the table, but only by declaring the intent."""
    cursor = MagicMock()
    cursor.rowcount = 42
    conn = _mock_conn(cursor)
    monkeypatch.setattr("nz_mcp.catalog.write.get_password", lambda _n: "pw")
    monkeypatch.setattr("nz_mcp.catalog.write.open_connection", lambda *_a, **_k: conn)
    out = execute_delete(
        _PROFILE,
        "DEV",
        "PUBLIC",
        "TAB",
        "1 = 1",
        dry_run=False,
        confirm=True,
        confirm_full_table=True,
    )
    assert out["deleted"] == 42
