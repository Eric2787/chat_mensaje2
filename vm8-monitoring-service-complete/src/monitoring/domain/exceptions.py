class MonitoringError(Exception):
    """Error base del dominio."""
class ServiceNotFound(MonitoringError):
    pass
class InvalidHeartbeat(MonitoringError):
    pass
class RepositoryError(MonitoringError):
    pass
