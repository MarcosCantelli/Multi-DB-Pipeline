"""Prova as migrations num banco DESCARTÁVEL: aplica tudo, desfaz tudo e aplica de novo.

Uso: python scripts/roundtrip.py <engine>. É o que a validação do GitHub Actions
roda. Nunca aponte para um banco com dados: todos os rollbacks são executados.
Por isso o host precisa ser local.
"""

import os
import sys
import time
from pathlib import Path

from multidb import runner
from multidb.cli import ADAPTERS
from multidb.core import discover_migrations

HOST_VARIABLES = {"mssqlserver": "MSSQL_HOST", "postgresql": "PGHOST"}


def wait_for(connect) -> None:
    """O contêiner leva alguns segundos para aceitar conexões."""
    for attempt in range(30):
        try:
            return connect()
        except Exception:
            if attempt == 29:
                raise
            time.sleep(3)


def create_mssqlserver_database() -> None:
    # No PostgreSQL o contêiner já cria o banco; o SQL Server não.
    database = os.environ["MSSQL_DATABASE"]
    os.environ["MSSQL_DATABASE"] = "master"

    def create() -> None:
        with ADAPTERS["mssqlserver"]() as adapter:
            adapter.connection.autocommit = True  # CREATE DATABASE não aceita transação
            adapter.connection.cursor().execute(f"CREATE DATABASE [{database}]")

    wait_for(create)
    os.environ["MSSQL_DATABASE"] = database


def main(engine: str) -> None:
    if os.environ.get(HOST_VARIABLES[engine]) not in ("127.0.0.1", "localhost"):
        sys.exit("ERRO: o roundtrip só roda contra um banco local e descartável")

    migrations = discover_migrations(Path("databases") / engine / "migrations")
    if engine == "mssqlserver":
        create_mssqlserver_database()
    else:
        wait_for(lambda: ADAPTERS[engine]().__enter__().close())

    with ADAPTERS[engine]() as adapter:
        runner.up(adapter, migrations, "validacao")
        while runner.down(adapter, migrations) is not None:
            pass
        runner.up(adapter, migrations, "validacao")
    print(f"OK: {len(migrations)} migration(s) validada(s).")


if __name__ == "__main__":
    main(sys.argv[1])
