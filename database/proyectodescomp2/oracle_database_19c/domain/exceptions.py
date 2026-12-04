class DatabaseSubsystemError(Exception):
    """Error base del subsistema."""
class DatabaseUnavailableError(DatabaseSubsystemError):
    """Oracle no está disponible."""
class MigrationIntegrityError(DatabaseSubsystemError):
    """Una migración aplicada cambió de contenido."""
class MigrationExecutionError(DatabaseSubsystemError):
    """Oracle rechazó una migración."""
