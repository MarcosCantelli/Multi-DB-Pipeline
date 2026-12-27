"""Linha de comando: multidb {status,up,down} <engine>."""

import argparse
import getpass
import os
import sys
from pathlib import Path

from multidb import runner
from multidb.adapters.base import Adapter
from multidb.core import MigrationError, discover_migrations


def _mssqlserver() -> Adapter:
    # Import tardio: o driver de uma engine só é exigido quando ela é usada.
    from multidb.adapters.mssqlserver import MssqlServerAdapter

    return MssqlServerAdapter.from_env()


def _postgresql() -> Adapter:
    from multidb.adapters.postgresql import PostgresqlAdapter

    return PostgresqlAdapter.from_env()


def _databricks() -> Adapter:
    from multidb.adapters.databricks import DatabricksAdapter

    return DatabricksAdapter.from_env()


ADAPTERS = {"databricks": _databricks, "mssqlserver": _mssqlserver, "postgresql": _postgresql}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="multidb", description="Runner de migrations")
    parser.add_argument("command", choices=["status", "up", "down"])
    parser.add_argument("engine", choices=sorted(ADAPTERS))
    parser.add_argument(
        "--dir", type=Path, help="pasta das migrations (padrão: databases/<engine>/migrations)"
    )
    args = parser.parse_args(argv)

    migrations_dir = args.dir or Path("databases") / args.engine / "migrations"
    applied_by = os.environ.get("APPLIED_BY") or getpass.getuser()

    try:
        # Lê o disco antes de conectar: erro de estrutura não chega ao banco.
        migrations = discover_migrations(migrations_dir)
        with ADAPTERS[args.engine]() as adapter:
            if args.command == "up":
                applied = runner.up(adapter, migrations, applied_by)
                print(f"{len(applied)} migration(s) aplicada(s).")
            elif args.command == "down":
                if runner.down(adapter, migrations) is None:
                    print("Nada para desfazer.")
            else:
                adapter.ensure_control_table()
                applied = adapter.applied_migrations()
                pending = runner.pending_migrations(migrations, applied)
                print(f"{len(applied)} aplicada(s), {len(pending)} pendente(s).")
                if applied:
                    # É a que o "down" desfaria: quem aprova precisa ver.
                    print(f"Última aplicada: V{max(applied)}")
                for migration in pending:
                    print(f"  V{migration.version}__{migration.description}")
    except KeyError as error:
        print(f"ERRO: variável de ambiente {error} não definida", file=sys.stderr)
        return 1
    except MigrationError as error:
        print(f"ERRO: {error}", file=sys.stderr)
        return 1
    except FileNotFoundError as error:
        print(f"ERRO: não encontrado: {error.filename}", file=sys.stderr)
        return 1
    except Exception as error:  # erro do driver/banco: cada engine tem o seu tipo
        print(f"ERRO: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
