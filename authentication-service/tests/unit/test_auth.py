import pytest
from uuid import UUID
from app.application.services import AuthService
from app.domain.models import *
from tests.fakes import make

def service():
 db,f,h,t,c=make(); return db,AuthService(f,h,t,c),c

def test_register_and_duplicate():
 db,s,c=service(); u=s.register('Alice','Alice@Example.test','Strong-Password-1!','Strong-Password-1!','c1'); assert u.email=='alice@example.test'
 with pytest.raises(ConflictError): s.register('alice','other@example.test','Strong-Password-1!','Strong-Password-1!','c2')
def test_login_refresh_rotation_and_reuse():
 db,s,c=service(); u=s.register('alice','a@b.test','Strong-Password-1!','Strong-Password-1!','c'); first=s.login('alice','Strong-Password-1!','c'); second=s.refresh(first['refresh_token'],'c'); assert second['refresh_token']!=first['refresh_token']
 with pytest.raises(ConflictError): s.refresh(first['refresh_token'],'c')
def test_lock_after_five_failures_and_unlock_by_time():
 db,s,c=service(); u=s.register('alice','a@b.test','Strong-Password-1!','Strong-Password-1!','c')
 for _ in range(5):
  with pytest.raises(AuthenticationError): s.login('alice','wrong','c')
 assert u.locked_until is not None
 with pytest.raises(AccountLockedError): s.login('alice','Strong-Password-1!','c')
 c.advance(minutes=16); result=s.login('alice','Strong-Password-1!','c'); assert result['token_type']=='Bearer'
def test_change_password_revokes_sessions():
 db,s,c=service(); u=s.register('alice','a@b.test','Strong-Password-1!','Strong-Password-1!','c'); s.login('alice','Strong-Password-1!','c'); count=s.change_password(u.user_id,'Strong-Password-1!','Different-Password-2!','Different-Password-2!','c'); assert count==1; assert all(x.revoked_at for x in db['sessions'].values())
def test_disabled_user_cannot_login():
 db,s,c=service(); u=s.register('alice','a@b.test','Strong-Password-1!','Strong-Password-1!','c'); u.status=UserStatus.DISABLED
 with pytest.raises(AccountLockedError): s.login('alice','Strong-Password-1!','c')
def test_password_policy_edges():
 p=PasswordPolicy(); p.validate('Strong-Password-1!')
 with pytest.raises(ValidationError): p.validate('weak')
