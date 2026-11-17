from typing import Optional

import pytest
from alembic.config import Config
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import AsyncEngine

from . import (
    _DBBackend,
    _down,
    _get_table_schema_info,
    _run_async,
    _TableSchemaInfo,
    _up,
    _verify_clean_state,
)

_DOWN = "b109a51ab9b6"
_UP = "5d472ea4b4be"
_INDEX_NAME = "ix_cumulative_llm_token_count_total"


@pytest.mark.parametrize(
    "migrate_index_concurrently",
    [
        pytest.param(False, id="default"),
        pytest.param(
            True,
            id="concurrently",
            marks=pytest.mark.skipif(
                "os.environ.get('CI_TEST_DB_BACKEND', 'sqlite').lower() != 'postgresql'",
                reason="CONCURRENTLY only applies to PostgreSQL",
            ),
        ),
    ],
)
async def test_drop_ix_cumulative_llm_token_count_total(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _db_backend: _DBBackend,
    _schema: str,
    migrate_index_concurrently: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if migrate_index_concurrently:
        monkeypatch.setenv("PHOENIX_MIGRATE_INDEX_CONCURRENTLY", "true")
    else:
        monkeypatch.delenv("PHOENIX_MIGRATE_INDEX_CONCURRENTLY", raising=False)

    def _spans_info(conn: Connection) -> Optional[_TableSchemaInfo]:
        return _get_table_schema_info(conn, "spans", _db_backend, _schema)

    await _verify_clean_state(_engine, _schema)
    await _up(_engine, _alembic_config, _DOWN, _schema)

    before_info = await _run_async(_engine, _spans_info)
    assert before_info is not None
    assert _INDEX_NAME in before_info["index_names"]

    await _up(_engine, _alembic_config, _UP, _schema)

    upgraded_info = await _run_async(_engine, _spans_info)
    assert upgraded_info is not None
    assert upgraded_info == _TableSchemaInfo(
        table_name="spans",
        column_names=before_info["column_names"],
        index_names=before_info["index_names"] - {_INDEX_NAME},
        constraint_names=before_info["constraint_names"],
        nullable_column_names=before_info["nullable_column_names"],
    )

    await _down(_engine, _alembic_config, _DOWN, _schema)

    downgraded_info = await _run_async(_engine, _spans_info)
    assert downgraded_info == before_info

    if _db_backend == "postgresql":

        def _is_valid(conn: Connection) -> Optional[bool]:
            return conn.execute(
                text("SELECT indisvalid FROM pg_index WHERE indexrelid = to_regclass(:name)"),
                {"name": _INDEX_NAME},
            ).scalar()

        assert await _run_async(_engine, _is_valid) is True

    await _up(_engine, _alembic_config, _UP, _schema)
    assert await _run_async(_engine, _spans_info) == upgraded_info
