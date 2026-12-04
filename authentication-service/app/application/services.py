"""Complete authentication use cases."""
from __future__ import annotations
from dataclasses import asdict
from datetime import timedelta
import secrets
from uuid import UUID,uuid4
from app.domain.models import *
from app.domain.repositories import UnitOfWork
from .ports import PasswordHasher,TokenService,Clock

class AuthService:
 def __init__(self,uow_factory,hasher:PasswordHasher,tokens:TokenService,clock:Clock,*,access_minutes=15,refresh_days=7,max_attempts=5,window_minutes=15,lock_minutes=15,initial_status=UserStatus.ACTIVE):
  self.uow_factory=uow_factory; self.hasher=hasher; self.tokens=tokens; self.clock=clock; self.policy=PasswordPolicy()
  self.refresh_days=refresh_days; self.max_attempts=max_attempts; self.window=timedelta(minutes=window_minutes); self.lock_for=timedelta(minutes=lock_minutes); self.initial_status=initial_status
 def register(self,username,email,password,confirmation,correlation_id):
  if password!=confirmation: raise ValidationError('Passwords do not match')
  if not username.strip() or len(username)>64: raise ValidationError('Invalid username')
  if '@' not in email or len(email)>254: raise ValidationError('Invalid email')
  self.policy.validate(password)
  with self.uow_factory() as u:
   if u.users.get_by_identifier(username) or u.users.get_by_identifier(email): raise ConflictError('Username or email already exists')
   user=User(username.strip(),normalize_email(email),self.hasher.hash(password),status=self.initial_status)
   u.users.add(user); u.events.add(AuthEvent('REGISTER','SUCCESS',self.clock.now(),correlation_id,user_id=user.user_id)); u.commit()
  return user
 def login(self,identifier,password,correlation_id,ip=None,user_agent=None):
  now=self.clock.now()
  with self.uow_factory() as u:
   user=u.users.get_by_identifier(identifier)
   if user is None:
    self.hasher.verify(self.hasher.hash('Dummy-Password-123!'),password)
    u.events.add(AuthEvent('LOGIN_FAILED','FAILURE',now,correlation_id,ip_address=ip,failure_code='INVALID_CREDENTIALS')); u.commit(); raise AuthenticationError('Invalid credentials')
   if user.status in {UserStatus.BLOCKED,UserStatus.DISABLED,UserStatus.PENDING}: raise AccountLockedError(user.locked_until)
   if user.is_temporarily_locked(now): raise AccountLockedError(user.locked_until)
   if not self.hasher.verify(user.password_hash,password):
    locked=user.register_failure(now,self.max_attempts,self.window,self.lock_for); u.users.save(user)
    u.events.add(AuthEvent('ACCOUNT_LOCKED' if locked else 'LOGIN_FAILED','FAILURE',now,correlation_id,user_id=user.user_id,ip_address=ip,failure_code='INVALID_CREDENTIALS')); u.commit(); raise AuthenticationError('Invalid credentials')
   if self.hasher.needs_rehash(user.password_hash): user.password_hash=self.hasher.hash(password)
   user.register_success(now); u.users.save(user)
   sid=uuid4(); raw,digest,rjti=self.tokens.new_refresh(sid)
   session=Session(user.user_id,digest,rjti,session_id=sid,expires_at=now+timedelta(days=self.refresh_days),ip_address=ip,user_agent=user_agent)
   u.sessions.add(session); u.events.add(AuthEvent('LOGIN_SUCCESS','SUCCESS',now,correlation_id,user_id=user.user_id,session_id=sid,ip_address=ip)); u.commit()
  access,ttl=self.tokens.issue_access(user.user_id,sid,[r.value for r in user.roles],now)
  return {'access_token':access,'refresh_token':raw,'token_type':'Bearer','expires_in':ttl,'refresh_expires_in':self.refresh_days*86400,'session_id':str(sid)}
 def refresh(self,raw,correlation_id):
  now=self.clock.now()
  try: sid_text,_=raw.split('.',1); sid=UUID(sid_text)
  except (ValueError,AttributeError): raise AuthenticationError('Invalid refresh token')
  with self.uow_factory() as u:
   old=u.sessions.get(sid)
   if old is None or not secrets.compare_digest(old.refresh_hash,self.tokens.hash_refresh(raw)): raise AuthenticationError('Invalid refresh token')
   if old.revoked_at is not None:
    u.sessions.revoke_family(old.family_id,now); u.events.add(AuthEvent('REFRESH_REUSE','FAILURE',now,correlation_id,user_id=old.user_id,session_id=old.session_id)); u.commit(); raise ConflictError('Refresh token reuse detected')
   if old.expires_at<=now: raise AuthenticationError('Expired refresh token')
   user=u.users.get_by_id(old.user_id)
   if user is None or user.status!=UserStatus.ACTIVE: raise AuthenticationError('Session unavailable')
   new_sid=uuid4(); raw2,digest2,jti2=self.tokens.new_refresh(new_sid)
   new=Session(user.user_id,digest2,jti2,session_id=new_sid,family_id=old.family_id,expires_at=now+timedelta(days=self.refresh_days),ip_address=old.ip_address,user_agent=old.user_agent)
   old.revoked_at=now; old.replaced_by=new_sid; u.sessions.save(old); u.sessions.add(new)
   u.events.add(AuthEvent('REFRESH','SUCCESS',now,correlation_id,user_id=user.user_id,session_id=new_sid)); u.commit()
  access,ttl=self.tokens.issue_access(user.user_id,new_sid,[r.value for r in user.roles],now)
  return {'access_token':access,'refresh_token':raw2,'token_type':'Bearer','expires_in':ttl,'refresh_expires_in':self.refresh_days*86400,'session_id':str(new_sid)}
 def logout(self,user_id,sid,correlation_id):
  now=self.clock.now()
  with self.uow_factory() as u:
   s=u.sessions.get(sid)
   if s and s.user_id==user_id and s.revoked_at is None: s.revoked_at=now; u.sessions.save(s)
   u.events.add(AuthEvent('LOGOUT','SUCCESS',now,correlation_id,user_id=user_id,session_id=sid)); u.commit()
 def logout_all(self,user_id,correlation_id):
  now=self.clock.now()
  with self.uow_factory() as u:
   count=u.sessions.revoke_all(user_id,now); u.events.add(AuthEvent('LOGOUT_ALL','SUCCESS',now,correlation_id,user_id=user_id)); u.commit(); return count
 def change_password(self,user_id,current,new,confirmation,correlation_id):
  if new!=confirmation: raise ValidationError('Passwords do not match')
  self.policy.validate(new); now=self.clock.now()
  with self.uow_factory() as u:
   user=u.users.get_by_id(user_id)
   if user is None or not self.hasher.verify(user.password_hash,current): raise AuthenticationError('Invalid credentials')
   user.password_hash=self.hasher.hash(new); user.password_changed_at=now; u.users.save(user); count=u.sessions.revoke_all(user_id,now)
   u.events.add(AuthEvent('PASSWORD_CHANGED','SUCCESS',now,correlation_id,user_id=user_id)); u.commit(); return count
 def me(self,user_id):
  with self.uow_factory() as u:
   user=u.users.get_by_id(user_id)
   if user is None: raise NotFoundError('User not found')
   return user
 def sessions(self,user_id):
  with self.uow_factory() as u: return u.sessions.list_for_user(user_id)
 def revoke_session(self,user_id,sid,correlation_id):
  now=self.clock.now()
  with self.uow_factory() as u:
   s=u.sessions.get(sid)
   if s is None or s.user_id!=user_id: raise NotFoundError('Session not found')
   s.revoked_at=now; u.sessions.save(s); u.events.add(AuthEvent('SESSION_REVOKED','SUCCESS',now,correlation_id,user_id=user_id,session_id=sid)); u.commit()

class AdminService:
 def __init__(self,uow_factory,clock): self.uow_factory=uow_factory; self.clock=clock
 def list_users(self,page,size):
  with self.uow_factory() as u: return u.users.list((page-1)*size,size)
 def get_user(self,uid):
  with self.uow_factory() as u:
   user=u.users.get_by_id(uid)
   if not user: raise NotFoundError('User not found')
   return user
 def status(self,actor,target,status,reason,cid):
  now=self.clock.now()
  with self.uow_factory() as u:
   user=u.users.get_by_id(target)
   if not user: raise NotFoundError('User not found')
   user.status=status; u.users.save(user)
   if status in {UserStatus.BLOCKED,UserStatus.DISABLED}: u.sessions.revoke_all(target,now)
   if status==UserStatus.ACTIVE: user.failed_login_count=0; user.locked_until=None
   u.events.add(AuthEvent('STATUS_CHANGED','SUCCESS',now,cid,user_id=target,failure_code=reason[:100])); u.commit(); return user
 def add_role(self,target,role,cid):
  with self.uow_factory() as u:
   user=u.users.get_by_id(target)
   if not user: raise NotFoundError('User not found')
   user.roles.add(role); u.users.save(user); u.events.add(AuthEvent('ROLE_ASSIGNED','SUCCESS',self.clock.now(),cid,user_id=target)); u.commit(); return user
 def remove_role(self,target,role,cid):
  with self.uow_factory() as u:
   user=u.users.get_by_id(target)
   if not user: raise NotFoundError('User not found')
   if role not in user.roles: raise NotFoundError('Role not assigned')
   user.roles.remove(role); u.users.save(user); u.events.add(AuthEvent('ROLE_REVOKED','SUCCESS',self.clock.now(),cid,user_id=target)); u.commit()
 def events(self,page,size):
  with self.uow_factory() as u: return u.events.list((page-1)*size,size)
