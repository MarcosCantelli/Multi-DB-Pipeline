"""Regras da esteira: o que aplicar, o que recusar. Não conhece nenhuma engine."""

from multidb.adapters.base import Adapter
from multidb.core import Migration, MigrationError


def pending_migrations(
    migrations: list[Migration], applied: dict[int, str]
) -> list[Migration]:
    """Compara disco x banco e retorna o que falta aplicar, em ordem de versão.

    Recusa continuar se o histórico do banco não bater com o repositório.
    """
    on_disk = {migration.version: migration for migration in migrations}
    last_applied = max(applied, default=0)

    for version, checksum in sorted(applied.items()):
        if version not in on_disk:
            raise MigrationError(f"V{version} está aplicada no banco, mas não existe no repositório")
        if on_disk[version].checksum != checksum:
            raise MigrationError(
                f"V{version} foi alterada depois de aplicada: crie uma nova migration"
            )

    pending = [migration for migration in migrations if migration.version not in applied]
    for migration in pending:
        if migration.version < last_applied:
            raise MigrationError(
                f"V{migration.version} é anterior à última aplicada (V{last_applied}): "
                "renumere para uma versão maior"
            )
    return pending


def up(adapter: Adapter, migrations: list[Migration], applied_by: str) -> list[Migration]:
    """Aplica as pendentes. Para na primeira que falhar."""
    adapter.ensure_control_table()
    pending = pending_migrations(migrations, adapter.applied_migrations())
    for migration in pending:
        print(f"Aplicando V{migration.version}__{migration.description}")
        adapter.apply(migration, applied_by)
    return pending


def down(adapter: Adapter, migrations: list[Migration]) -> Migration | None:
    """Desfaz somente a última migration aplicada."""
    adapter.ensure_control_table()
    applied = adapter.applied_migrations()
    if not applied:
        return None

    # Valida o histórico antes: não desfazer com um down.sql diferente do aplicado.
    pending_migrations(migrations, applied)
    last = next(m for m in migrations if m.version == max(applied))
    print(f"Desfazendo V{last.version}__{last.description}")
    adapter.rollback(last)
    return last
