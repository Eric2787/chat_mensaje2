"""Domain entities and policies with no framework dependencies."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import StrEnum
import re
from uuid import UUID, uuid4

class UserStatus(StrEnum):
    PENDING="PENDING"; ACTIVE="ACTIVE"; BLOCKED="BLOCKED"; DISABLED="DISABLED"
class RoleName(StrEnum):
    USER="USER"; ADMIN="ADMIN"
class DomainError(Exception): """Base business error."""
class ConflictError(DomainError): """Conflicting resource."""
class AuthenticationError(DomainError): """Invalid authentication."""
class AuthorizationError(DomainError): """Insufficient privileges."""
class NotFoundError(DomainError): """Resource not found."""
class AccountLockedError(DomainError):
    def __init__(self, locked_until: datetime | None=None): super().__init__('Account locked'); self.locked_until=locked_until
class ValidationError(DomainError): """Business validation failed."""
class DatabaseUnavailableError(DomainError): """Database unavailable."""

@dataclass(slots=True)
class PasswordPolicy:
    minimum: int=12; maximum: int=128
    def validate(self, value: str) -> None:
        checks=[(len(value)>=self.minimum,'minimum length'),(len(value)<=self.maximum,'maximum length'),
                (bool(re.search(r'[A-Z]',value)),'uppercase'),(bool(re.search(r'[a-z]',value)),'lowercase'),
                (bool(re.search(r'\d',value)),'number'),(bool(re.search(r'[^A-Za-z0-9]',value)),'special character')]
        missing=[name for ok,name in checks if not ok]
        if missing: raise ValidationError('Password policy failed: '+', '.join(missing))

def utcnow() -> datetime: return datetime.now(timezone.utc)
def normalize_email(value: str) -> str: return value.strip().casefold()
def normalize_username(value: str) -> str: return value.strip().casefold()

@dataclass(slots=True)
class User:
    username: str; email: str; password_hash: str
    user_id: UUID=field(default_factory=uuid4); status: UserStatus=UserStatus.ACTIVE
    roles: set[RoleName]=field(default_factory=lambda:{RoleName.USER})
    failed_login_count: int=0; failed_window_started_at: datetime|None=None; locked_until: datetime|None=None
    password_changed_at: datetime=field(default_factory=utcnow); created_at: datetime=field(default_factory=utcnow); updated_at: datetime=field(default_factory=utcnow)
    @property
    def username_normalized(self)->str: return normalize_username(self.username)
    @property
    def email_normalized(self)->str: return normalize_email(self.email)
    def is_temporarily_locked(self, now:datetime)->bool: return self.locked_until is not None and self.locked_until>now
    def register_failure(self,now:datetime,max_attempts:int,window:timedelta,lock_for:timedelta)->bool:
        if self.failed_window_started_at is None or now-self.failed_window_started_at>window:
            self.failed_window_started_at=now; self.failed_login_count=1
        else: self.failed_login_count+=1
        if self.failed_login_count>=max_attempts:
            self.locked_until=now+lock_for; return True
        return False
    def register_success(self,now:datetime)->None:
        self.failed_login_count=0; self.failed_window_started_at=None; self.locked_until=None; self.updated_at=now

@dataclass(slots=True)
class Session:
    user_id: UUID; refresh_hash: str; refresh_jti: UUID
    session_id: UUID=field(default_factory=uuid4); family_id: UUID=field(default_factory=uuid4)
    issued_at: datetime=field(default_factory=utcnow); expires_at: datetime=field(default_factory=lambda:utcnow()+timedelta(days=7))
    revoked_at: datetime|None=None; replaced_by: UUID|None=None; ip_address:str|None=None; user_agent:str|None=None
    def active(self,now:datetime)->bool: return self.revoked_at is None and self.expires_at>now

@dataclass(slots=True)
class AuthEvent:
    event_type:str; result:str; occurred_at:datetime; correlation_id:str
    user_id:UUID|None=None; session_id:UUID|None=None; ip_address:str|None=None; failure_code:str|None=None
