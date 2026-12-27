import os
import re

from multidb.adapters.base import Adapter
from multidb.core import Migration, MigrationError

# Trechos em que um ";" não separa comandos: strings, nomes entre crases,
# blocos $$ e comentários. O resto é consumido até o próximo caractere especial.
TOKEN_PATTERN = re.compile(
    r"(?P<comment>--[^\n]*|/\*[\s\S]*?\*/)"
    r"""|'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`[^`]*`|\$\$[\s\S]*?\$\$"""
    r"|(?P<end>;)"
    r"""|[^'"`$\-/;]+|[\s\S]"""
)


def split_statements(sql: str) -> list[str]:
    """Divide o script nos ";", pois o Databricks recebe um comando por vez.

    Não entende blocos BEGIN ... END (SQL scripting).
    """
    statements, current, has_code = [], [], False
    for match in TOKEN_PATTERN.finditer(sql):
        if match.lastgroup == "end":
            if has_code:
                statements.append("".join(current).strip())
            current, has_code = [], False
            continue
        current.append(match.group())
        if match.lastgroup != "comment" and match.group().strip():
            has_code = True
    if has_code:
        statements.append("".join(current).strip())
    return statements


class DatabricksAdapter(Adapter):
    # Cada comando é confirmado na hora: falha no meio deixa alterações parciais.
    transactional_ddl = False

    def __init__(self, host: str, http_path: str, token: str, catalog: str) -> None:
        self.host = host
        self.http_path = http_path
        self.token = token
        self.catalog = catalog
        quoted = catalog.replace("`", "``")
        self.use_catalog = f"USE CATALOG `{quoted}`"
        self.control_table = f"`{quoted}`.`default`.schema_migrations"
        self.connection = None

    @classmethod
    def from_env(cls) -> "DatabricksAdapter":
        return cls(
            host=os.environ["DATABRICKS_HOST"],
            http_path=os.environ["DATABRICKS_HTTP_PATH"],
            token=os.environ["DATABRICKS_TOKEN"],
            catalog=os.environ["DATABRICKS_CATALOG"],
        )

    def connect(self) -> None:
        from databricks import sql

        # O catálogo da conexão vale para "schema.tabela" e guarda o histórico.
        # A query pode usar outros, com USE CATALOG ou catalogo.schema.tabela.
        print(f"Catálogo padrão: {self.catalog}", flush=True)
        self.connection = sql.connect(
            server_hostname=self.host,
            http_path=self.http_path,
            access_token=self.token,
            catalog=self.catalog,
        )

    def close(self) -> None:
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def ensure_control_table(self) -> None:
        self._execute(
            f"CREATE TABLE IF NOT EXISTS {self.control_table} ("
            "version INT NOT NULL, description STRING NOT NULL, checksum STRING NOT NULL, "
            "applied_by STRING NOT NULL, applied_at TIMESTAMP NOT NULL)"
        )

    def applied_migrations(self) -> dict[int, str]:
        with self.connection.cursor() as cursor:
            cursor.execute(f"SELECT version, checksum FROM {self.control_table}")
            return {version: checksum for version, checksum in cursor.fetchall()}

    def apply(self, migration: Migration, applied_by: str) -> None:
        self._run_script(migration.up_path.read_text(encoding="utf-8-sig"))
        self._execute(
            f"INSERT INTO {self.control_table} VALUES "
            "(:version, :description, :checksum, :applied_by, current_timestamp())",
            {
                "version": migration.version,
                "description": migration.description,
                "checksum": migration.checksum,
                "applied_by": applied_by,
            },
        )

    def rollback(self, migration: Migration) -> None:
        self._run_script(migration.down_path.read_text(encoding="utf-8-sig"))
        self._execute(
            f"DELETE FROM {self.control_table} WHERE version = :version",
            {"version": migration.version},
        )

    def _execute(self, statement: str, params: dict | None = None) -> None:
        with self.connection.cursor() as cursor:
            cursor.execute(statement, params)

    def _run_script(self, script: str) -> None:
        statements = split_statements(script)
        # Um USE CATALOG ou USE SCHEMA de uma migration não vaza para a seguinte.
        self._execute(self.use_catalog)
        self._execute("USE SCHEMA `default`")
        for number, statement in enumerate(statements, start=1):
            try:
                self._execute(statement)
            except Exception as error:
                raise MigrationError(
                    f"comando {number} de {len(statements)} falhou. Sem transação, os "
                    f"{number - 1} anteriores continuam aplicados: confira o banco.\n{error}"
                ) from error
