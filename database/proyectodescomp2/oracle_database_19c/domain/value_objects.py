"""Value objects del subsistema Oracle."""
from dataclasses import dataclass
import re

_VERSION = re.compile(r"^[0-9]{3}_[a-z0-9_]+$")

@dataclass(frozen=True, slots=True)
class MigrationId:
    value: str
    def __post_init__(self) -> None:
        if not _VERSION.fullmatch(self.value):
            raise ValueError("Identificador de migración inválido")

@dataclass(frozen=True, slots=True)
class SqlChecksum:
    value: str
    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-f0-9]{64}", self.value):
            raise ValueError("Checksum SHA-256 inválido")
