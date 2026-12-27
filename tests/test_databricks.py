import pytest

from multidb.adapters.databricks import DatabricksAdapter, split_statements
from multidb.core import MigrationError


def test_splits_on_semicolon():
    assert split_statements("CREATE SCHEMA a;\nCREATE TABLE a.t (id INT);\n") == [
        "CREATE SCHEMA a",
        "CREATE TABLE a.t (id INT)",
    ]


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT 'a;b'",
        "SELECT 'it\\'s; ok'",
        'SELECT "a;b"',
        "SELECT `a;b` FROM t",
        "SELECT 1 -- um; dois\n, 2",
        "SELECT /* um; dois */ 1",
        "CREATE FUNCTION f() RETURNS INT LANGUAGE PYTHON AS $$\nx = 1; return x\n$$",
    ],
)
def test_keeps_semicolon_inside_quotes_and_comments(statement):
    assert split_statements(statement + ";") == [statement]


def test_drops_chunks_with_only_comments():
    assert split_statements("SELECT 1;\n-- fim\n") == ["SELECT 1"]


def test_failure_reports_how_far_it_got(monkeypatch):
    adapter = DatabricksAdapter("host", "path", "token", "catalogo")

    def execute(statement, params=None):
        if statement == "erro":
            raise RuntimeError("falhou")

    monkeypatch.setattr(adapter, "_execute", execute)

    with pytest.raises(MigrationError, match="comando 2 de 3 falhou"):
        adapter._run_script("ok; erro; ok;")


def test_each_script_starts_in_the_default_catalog(monkeypatch):
    adapter = DatabricksAdapter("host", "path", "token", "padrao")
    executed = []
    monkeypatch.setattr(adapter, "_execute", lambda statement, params=None: executed.append(statement))

    adapter._run_script("USE CATALOG outro; SELECT 1 FROM terceiro.s.t;")

    assert executed == [
        "USE CATALOG `padrao`",
        "USE SCHEMA `default`",
        "USE CATALOG outro",
        "SELECT 1 FROM terceiro.s.t",
    ]
