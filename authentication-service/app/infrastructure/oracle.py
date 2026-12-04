"""Oracle 19c pool, repositories and transactional Unit of Work."""
from __future__ import annotations
from datetime import datetime
from uuid import UUID
from app.domain.models import *
from app.domain.repositories import *
class OraclePool:
 def __init__(self,settings): self.settings=settings; self.pool=None
 def open(self):
  import oracledb
  self.pool=oracledb.create_pool(user=self.settings.oracle_user,password=self.settings.oracle_password,dsn=self.settings.dsn,min=self.settings.oracle_pool_min,max=self.settings.oracle_pool_max,increment=self.settings.oracle_pool_increment,getmode=oracledb.POOL_GETMODE_TIMEDWAIT,wait_timeout=5000,ping_interval=60)
 def close(self):
  if self.pool: self.pool.close(force=True); self.pool=None
 def acquire(self):
  if self.pool is None: raise DatabaseUnavailableError('Oracle pool is not open')
  try: return self.pool.acquire()
  except Exception as exc: raise DatabaseUnavailableError('Oracle unavailable') from exc
 def ping(self):
  with self.acquire() as c:
   with c.cursor() as cur: cur.execute('SELECT 1 FROM DUAL'); return cur.fetchone()[0]==1

def map_user(row,roles=None):
 return User(row[1],row[3],row[5],UUID(row[0]),UserStatus(row[6]),set(roles or [RoleName.USER]),row[7],row[8],row[9],row[10],row[11],row[12])
class OracleUserRepo(UserRepository):
 def __init__(self,c): self.c=c
 def _roles(self,uid):
  with self.c.cursor() as x: x.execute('SELECT r.role_name FROM app_roles r JOIN user_app_roles ur ON ur.role_id=r.role_id WHERE ur.user_id=:id',id=str(uid)); return {RoleName(r[0]) for r in x}
 def get_by_id(self,uid):
  with self.c.cursor() as x: x.execute('SELECT user_id,username,username_normalized,email,email_normalized,password_hash,status,failed_login_count,failed_window_started_at,locked_until,password_changed_at,created_at,updated_at FROM users WHERE user_id=:id',id=str(uid)); r=x.fetchone(); return map_user(r,self._roles(uid)) if r else None
 def get_by_identifier(self,v):
  n=v.strip().casefold()
  with self.c.cursor() as x: x.execute('SELECT user_id,username,username_normalized,email,email_normalized,password_hash,status,failed_login_count,failed_window_started_at,locked_until,password_changed_at,created_at,updated_at FROM users WHERE username_normalized=:n OR email_normalized=:n',n=n); r=x.fetchone(); return map_user(r,self._roles(UUID(r[0]))) if r else None
 def add(self,u):
  with self.c.cursor() as x:
   x.execute('INSERT INTO users(user_id,username,username_normalized,email,email_normalized,password_hash,status,failed_login_count,password_changed_at,created_at,updated_at) VALUES(:id,:un,:unn,:em,:emn,:ph,:st,0,:now,:now,:now)',id=str(u.user_id),un=u.username,unn=u.username_normalized,em=u.email,emn=u.email_normalized,ph=u.password_hash,st=u.status.value,now=u.created_at)
   x.execute("INSERT INTO user_app_roles(user_id,role_id,assigned_at) SELECT :id,role_id,:now FROM app_roles WHERE role_name='USER'",id=str(u.user_id),now=u.created_at)
 def save(self,u):
  with self.c.cursor() as x:
   x.execute('UPDATE users SET password_hash=:ph,status=:st,failed_login_count=:fc,failed_window_started_at=:fw,locked_until=:lu,password_changed_at=:pc,updated_at=:up WHERE user_id=:id',ph=u.password_hash,st=u.status.value,fc=u.failed_login_count,fw=u.failed_window_started_at,lu=u.locked_until,pc=u.password_changed_at,up=u.updated_at,id=str(u.user_id))
   for role in u.roles: x.execute('MERGE INTO user_app_roles d USING (SELECT :uid user_id,role_id FROM app_roles WHERE role_name=:rn) s ON(d.user_id=s.user_id AND d.role_id=s.role_id) WHEN NOT MATCHED THEN INSERT(user_id,role_id,assigned_at) VALUES(s.user_id,s.role_id,SYSTIMESTAMP)',uid=str(u.user_id),rn=role.value)
   x.execute("DELETE FROM user_app_roles WHERE user_id=:uid AND role_id IN (SELECT role_id FROM app_roles WHERE role_name NOT IN ('"+"','".join(r.value for r in u.roles)+"'))",uid=str(u.user_id))
 def list(self,offset,limit):
  sql='SELECT user_id,username,username_normalized,email,email_normalized,password_hash,status,failed_login_count,failed_window_started_at,locked_until,password_changed_at,created_at,updated_at FROM users ORDER BY created_at OFFSET :o ROWS FETCH NEXT :l ROWS ONLY'
  with self.c.cursor() as x: x.execute(sql,o=offset,l=limit); rows=x.fetchall(); x.execute('SELECT COUNT(*) FROM users'); total=x.fetchone()[0]
  return [map_user(r,self._roles(UUID(r[0]))) for r in rows],total
class OracleSessionRepo(SessionRepository):
 def __init__(self,c): self.c=c
 def _map(self,r): return Session(UUID(r[1]),r[3],UUID(r[4]),UUID(r[0]),UUID(r[2]),r[7],r[8],r[9],UUID(r[5]) if r[5] else None,r[10],r[11])
 def add(self,s):
  with self.c.cursor() as x: x.execute('INSERT INTO user_sessions(session_id,user_id,family_id,refresh_token_hash,refresh_jti,replaced_by_session_id,issued_at,expires_at,revoked_at,ip_address,user_agent) VALUES(:sid,:uid,:fid,:h,:j,NULL,:i,:e,NULL,:ip,:ua)',sid=str(s.session_id),uid=str(s.user_id),fid=str(s.family_id),h=s.refresh_hash,j=str(s.refresh_jti),i=s.issued_at,e=s.expires_at,ip=s.ip_address,ua=s.user_agent)
 def get(self,sid):
  with self.c.cursor() as x: x.execute('SELECT session_id,user_id,family_id,refresh_token_hash,refresh_jti,replaced_by_session_id,0,issued_at,expires_at,revoked_at,ip_address,user_agent FROM user_sessions WHERE session_id=:id FOR UPDATE',id=str(sid)); r=x.fetchone(); return self._map(r) if r else None
 def find_by_refresh_jti(self,jti):
  with self.c.cursor() as x: x.execute('SELECT session_id,user_id,family_id,refresh_token_hash,refresh_jti,replaced_by_session_id,0,issued_at,expires_at,revoked_at,ip_address,user_agent FROM user_sessions WHERE refresh_jti=:j',j=str(jti)); r=x.fetchone(); return self._map(r) if r else None
 def save(self,s):
  with self.c.cursor() as x: x.execute('UPDATE user_sessions SET revoked_at=:r,replaced_by_session_id=:rb WHERE session_id=:id',r=s.revoked_at,rb=str(s.replaced_by) if s.replaced_by else None,id=str(s.session_id))
 def list_for_user(self,uid):
  with self.c.cursor() as x: x.execute('SELECT session_id,user_id,family_id,refresh_token_hash,refresh_jti,replaced_by_session_id,0,issued_at,expires_at,revoked_at,ip_address,user_agent FROM user_sessions WHERE user_id=:u ORDER BY issued_at DESC',u=str(uid)); return [self._map(r) for r in x]
 def revoke_all(self,uid,at):
  with self.c.cursor() as x: x.execute('UPDATE user_sessions SET revoked_at=:at WHERE user_id=:u AND revoked_at IS NULL',at=at,u=str(uid)); return x.rowcount
 def revoke_family(self,fid,at):
  with self.c.cursor() as x: x.execute('UPDATE user_sessions SET revoked_at=COALESCE(revoked_at,:at) WHERE family_id=:f',at=at,f=str(fid)); return x.rowcount
class OracleEventRepo(EventRepository):
 def __init__(self,c): self.c=c
 def add(self,e):
  with self.c.cursor() as x: x.execute('INSERT INTO auth_events(event_id,user_id,session_id,event_type,result,ip_address,correlation_id,failure_code,occurred_at) VALUES(auth_events_seq.NEXTVAL,:u,:s,:t,:r,:ip,:c,:f,:o)',u=str(e.user_id) if e.user_id else None,s=str(e.session_id) if e.session_id else None,t=e.event_type,r=e.result,ip=e.ip_address,c=e.correlation_id,f=e.failure_code,o=e.occurred_at)
 def list(self,offset,limit):
  with self.c.cursor() as x:
   x.execute('SELECT event_type,result,occurred_at,correlation_id,user_id,session_id,ip_address,failure_code FROM auth_events ORDER BY occurred_at DESC OFFSET :o ROWS FETCH NEXT :l ROWS ONLY',o=offset,l=limit); rows=x.fetchall(); x.execute('SELECT COUNT(*) FROM auth_events'); total=x.fetchone()[0]
  return [AuthEvent(r[0],r[1],r[2],r[3],UUID(r[4]) if r[4] else None,UUID(r[5]) if r[5] else None,r[6],r[7]) for r in rows],total
class OracleUOW(UnitOfWork):
 def __init__(self,pool): self.pool=pool; self.conn=None
 def __enter__(self):
  self.conn=self.pool.acquire(); self.users=OracleUserRepo(self.conn); self.sessions=OracleSessionRepo(self.conn); self.events=OracleEventRepo(self.conn); return self
 def commit(self): self.conn.commit()
 def rollback(self): self.conn.rollback()
 def __exit__(self,typ,val,tb):
  try: self.rollback() if typ else None
  finally: self.conn.close()
