"""Casos de uso exclusivos del subsistema Oracle."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from domain.exceptions import DatabaseUnavailableError, MigrationIntegrityError
from domain.interfaces import DatabaseHealthPort, MigrationRepository

@dataclass(slots=True)
class CheckDatabaseHealth:
    health: DatabaseHealthPort
    def execute(self) -> tuple[bool, str]:
        ok, version = self.health.ping()
        if not ok:
            raise DatabaseUnavailableError("Oracle Database no responde")
        return ok, version

@dataclass(slots=True)
class ListSchemaVersions:
    repository: MigrationRepository
    def execute(self):
        return self.repository.list_versions()

@dataclass(slots=True)
class ApplyPendingMigrations:
    repository: MigrationRepository
    migrations_path: Path
    def execute(self) -> tuple[list[str], list[str]]:
        applied, skipped = [], []
        for path in sorted(self.migrations_path.glob("[0-9][0-9][0-9]_*.sql")):
            version = path.stem
            script = path.read_text(encoding="utf-8")
            checksum = sha256(script.encode()).hexdigest()
            current = self.repository.find(version)
            if current:
                if current.checksum != checksum:
                    raise MigrationIntegrityError(
                        f"La migración aplicada {version} fue modificada"
                    )
                skipped.append(version)
                continue
            self.repository.execute_script(version, version.replace("_", " "), checksum, script)
            applied.append(version)
        return applied, skipped
