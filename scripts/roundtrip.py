"""Prova as migrations num banco DESCARTÁVEL: aplica tudo, desfaz tudo e aplica de novo.

Usado na validação do GitHub Actions. Nunca aponte para um banco com dados:
todos os rollbacks são executados. Por isso o host precisa ser local.
"""

import os
import sys
import time
from pathlib import Path

from multidb import runner
from multidb.adapters.mssqlserver import MssqlServerAdapter
from multidb.core import discover_migrations

DATABASE = "multidb_validacao"


def create_database() -> None:
    """Espera o SQL Server subir e cria o banco da validação."""
    os.environ["MSSQL_DATABASE"] = "master"
    for attempt in range(30):
        try:
            with MssqlServerAdapter.from_env() as adapter:
                adapter.connection.autocommit = True  # CREATE DATABASE não aceita transação
                adapter.connection.cursor().execute(f"CREATE DATABASE {DATABASE}")
            return
        except Exception:
            if attempt == 29:
                raise
            time.sleep(3)


def main() -> None:
    if os.environ.get("MSSQL_HOST") not in ("127.0.0.1", "localhost"):
        sys.exit("ERRO: o roundtrip só roda contra um SQL Server local e descartável")

    migrations = discover_migrations(Path("databases/mssqlserver/migrations"))
    create_database()
    os.environ["MSSQL_DATABASE"] = DATABASE

    with MssqlServerAdapter.from_env() as adapter:
        runner.up(adapter, migrations, "validacao")
        while runner.down(adapter, migrations) is not None:
            pass
        runner.up(adapter, migrations, "validacao")


if __name__ == "__main__":
    main()
