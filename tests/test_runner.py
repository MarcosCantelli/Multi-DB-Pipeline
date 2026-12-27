from pathlib import Path

import pytest

from multidb import runner
from multidb.core import Migration, MigrationError


def migration(version: int, checksum: str = "abc") -> Migration:
    return Migration(version, f"v{version}", Path("up.sql"), Path("down.sql"), checksum)


class FakeAdapter:
    """Banco de mentira em memória: testa as regras sem precisar de servidor."""

    def __init__(self, applied: dict[int, str] | None = None) -> None:
        self.applied = dict(applied or {})

    def ensure_control_table(self) -> None:
        pass

    def applied_migrations(self) -> dict[int, str]:
        return dict(self.applied)

    def apply(self, m: Migration, applied_by: str) -> None:
        self.applied[m.version] = m.checksum

    def rollback(self, m: Migration) -> None:
        del self.applied[m.version]


def test_up_applies_only_pending():
    adapter = FakeAdapter({1: "abc"})

    done = runner.up(adapter, [migration(1), migration(2)], "teste")

    assert [m.version for m in done] == [2]
    assert sorted(adapter.applied) == [1, 2]


@pytest.mark.parametrize(
    ("applied", "versions", "message"),
    [
        ({1: "outro"}, [1], "alterada"),
        ({2: "abc"}, [1, 2], "anterior"),
        ({1: "abc"}, [], "não existe"),
    ],
)
def test_refuses_inconsistent_history(applied, versions, message):
    with pytest.raises(MigrationError, match=message):
        runner.pending_migrations([migration(v) for v in versions], applied)


def test_down_reverts_only_the_last():
    adapter = FakeAdapter({1: "abc", 2: "abc"})

    runner.down(adapter, [migration(1), migration(2)])

    assert list(adapter.applied) == [1]


def test_down_with_empty_database_does_nothing():
    assert runner.down(FakeAdapter(), [migration(1)]) is None
