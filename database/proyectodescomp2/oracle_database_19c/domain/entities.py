"""Entidades propias del subsistema de base de datos."""
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

class MigrationState(StrEnum):
    PENDING = "pending"
    APPLIED = "applied"
    FAILED = "failed"

@dataclass(frozen=True, slots=True)
class SchemaVersion:
    """Versión de esquema registrada por una migración inmutable."""
    version: str
    description: str
    checksum: str
    state: MigrationState
    applied_at: datetime | None = None
