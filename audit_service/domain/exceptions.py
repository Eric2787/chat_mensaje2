class AuditError(Exception): pass
class AuditEventNotFound(AuditError): pass
class AuditConflict(AuditError): pass
class InvalidAuditEvent(AuditError): pass
class RepositoryUnavailable(AuditError): pass
