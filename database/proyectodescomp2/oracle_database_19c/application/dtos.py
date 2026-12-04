"""DTOs propios de administración del esquema."""
from datetime import datetime
from pydantic import BaseModel, Field

class HealthResponse(BaseModel):
    status: str
    database_version: str

class MigrationResponse(BaseModel):
    version: str
    description: str
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    state: str
    applied_at: datetime | None

class ApplyMigrationsResponse(BaseModel):
    applied: list[str]
    skipped: list[str]
