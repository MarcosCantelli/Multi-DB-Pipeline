import os

import psycopg

from multidb.adapters.base import Adapter
from multidb.core import Migration

CONTROL_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS public.schema_migrations (
    version     INTEGER     NOT NULL PRIMARY KEY,
    description TEXT        NOT NULL,
    checksum    CHAR(64)    NOT NULL,
    applied_by  TEXT        NOT NULL,
    applied_at  TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


class PostgresqlAdapter(Adapter):
    # O PostgreSQL desfaz também DDL: a migration entra inteira ou não entra.
    # Em troca, comandos que não aceitam transação (ex.: CREATE DATABASE,
    # CREATE INDEX CONCURRENTLY) não podem ir numa migration.
    transactional_ddl = True

    def __init__(self, host: str, port: int, database: str, user: str, password: str) -> None:
        self.connection_params = {
            "host": host,
            "port": port,
            "dbname": database,
            "user": user,
            "password": password,
        }
        self.connection = None

    @classmethod
    def from_env(cls) -> "PostgresqlAdapter":
        """Usa as variáveis padrão do PostgreSQL (PG*), as mesmas do psql."""
        return cls(
            host=os.environ["PGHOST"],
            port=int(os.environ.get("PGPORT", "5432")),
            database=os.environ["PGDATABASE"],
            user=os.environ["PGUSER"],
            password=os.environ["PGPASSWORD"],
        )

    def connect(self) -> None:
        self.connection = psycopg.connect(**self.connection_params, connect_timeout=10)

    def close(self) -> None:
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def ensure_control_table(self) -> None:
        self.connection.execute(CONTROL_TABLE_DDL)
        self.connection.commit()

    def applied_migrations(self) -> dict[int, str]:
        rows = self.connection.execute(
            "SELECT version, checksum FROM public.schema_migrations"
        ).fetchall()
        self.connection.commit()
        return dict(rows)

    def apply(self, migration: Migration, applied_by: str) -> None:
        self._run_in_transaction(
            migration.up_path.read_text(encoding="utf-8-sig"),
            "INSERT INTO public.schema_migrations (version, description, checksum, applied_by) "
            "VALUES (%s, %s, %s, %s)",
            (migration.version, migration.description, migration.checksum, applied_by),
        )

    def rollback(self, migration: Migration) -> None:
        self._run_in_transaction(
            migration.down_path.read_text(encoding="utf-8-sig"),
            "DELETE FROM public.schema_migrations WHERE version = %s",
            (migration.version,),
        )

    def _run_in_transaction(self, script: str, control_sql: str, params: tuple) -> None:
        """Executa o script e o registro de controle numa única transação."""
        try:
            # Sem parâmetros, o script vai inteiro ao servidor: vários comandos
            # e corpos de função com $$ funcionam sem precisar dividir.
            self.connection.execute(script)
            self.connection.execute(control_sql, params)
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
