from copy import deepcopy
from datetime import datetime,timezone,timedelta
from uuid import UUID,uuid4
from app.domain.repositories import *
from app.application.ports import *
class Users(UserRepository):
 def __init__(self,db): self.db=db
 def get_by_id(self,i): return self.db['users'].get(i)
 def get_by_identifier(self,v):
  n=v.strip().casefold(); return next((u for u in self.db['users'].values() if u.username_normalized==n or u.email_normalized==n),None)
 def add(self,u): self.db['users'][u.user_id]=u
 def save(self,u): self.db['users'][u.user_id]=u
 def list(self,o,l):
  a=list(self.db['users'].values()); return a[o:o+l],len(a)
class Sessions(SessionRepository):
 def __init__(self,db): self.db=db
 def add(self,s): self.db['sessions'][s.session_id]=s
 def get(self,i): return self.db['sessions'].get(i)
 def find_by_refresh_jti(self,j): return next((s for s in self.db['sessions'].values() if s.refresh_jti==j),None)
 def save(self,s): self.db['sessions'][s.session_id]=s
 def list_for_user(self,u): return [s for s in self.db['sessions'].values() if s.user_id==u]
 def revoke_all(self,u,at):
  items=[s for s in self.db['sessions'].values() if s.user_id==u and s.revoked_at is None]
  for s in items:s.revoked_at=at
  return len(items)
 def revoke_family(self,f,at):
  items=[s for s in self.db['sessions'].values() if s.family_id==f]
  for s in items:s.revoked_at=s.revoked_at or at
  return len(items)
class Events(EventRepository):
 def __init__(self,db): self.db=db
 def add(self,e): self.db['events'].append(e)
 def list(self,o,l): return self.db['events'][o:o+l],len(self.db['events'])
class UOW(UnitOfWork):
 def __init__(self,db): self.db=db; self.users=Users(db); self.sessions=Sessions(db); self.events=Events(db)
 def __enter__(self): return self
 def __exit__(self,*a): return False
 def commit(self): self.db['commits']+=1
 def rollback(self): self.db['rollbacks']+=1
class FakeHasher(PasswordHasher):
 def hash(self,p): return 'hash:'+p
 def verify(self,h,p): return h=='hash:'+p
 def needs_rehash(self,h): return False
class FakeTokens(TokenService):
 def issue_access(self,u,s,r,n): return f'access:{u}:{s}:{",".join(r)}',900
 def decode_access(self,t):
  _,u,s,roles=t.split(':'); return {'sub':u,'sid':s,'roles':roles.split(','),'jti':str(uuid4()),'iat':1,'nbf':1,'exp':9999999999,'iss':'test','aud':'test'}
 def new_refresh(self,s):
  raw=f'{s}.secret'; return raw,self.hash_refresh(raw),uuid4()
 def hash_refresh(self,t): return 'digest:'+t
 def jwks(self): return {'keys':[]}
class FakeClock(Clock):
 def __init__(self): self.value=datetime(2026,1,1,tzinfo=timezone.utc)
 def now(self): return self.value
 def advance(self,**kw): self.value+=timedelta(**kw)
def make():
 db={'users':{},'sessions':{},'events':[],'commits':0,'rollbacks':0}; return db,lambda:UOW(db),FakeHasher(),FakeTokens(),FakeClock()
