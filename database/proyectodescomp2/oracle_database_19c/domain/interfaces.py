"""Puertos del dominio; no implementan servicios externos."""
from abc import ABC, abstractmethod
from domain.entities import SchemaVersion

class DatabaseHealthPort(ABC):
    @abstractmethod
    def ping(self) -> tuple[bool, str]: ...

class MigrationRepository(ABC):
    @abstractmethod
    def list_versions(self) -> list[SchemaVersion]: ...
    @abstractmethod
    def find(self, version: str) -> SchemaVersion | None: ...
    @abstractmethod
    def execute_script(self, version: str, description: str,
                       checksum: str, script: str) -> None: ...
