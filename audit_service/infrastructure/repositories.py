import hashlib,json
from datetime import timezone
import oracledb
from domain.entities import AuditEvent
from domain.enums import ActorType, AuditOutcome, AuditSeverity
from domain.exceptions import AuditConflict, RepositoryUnavailable
from domain.repositories import AuditFilter, AuditRepository
class OracleAuditRepository(AuditRepository):
    def __init__(self,pool): self.pool=pool
    @staticmethod
    def _canonical(e:AuditEvent,seq:int,prev:str)->str:
        obj={"sequence_no":seq,"event_id":e.event_id,"occurred_at":e.occurred_at.astimezone(timezone.utc).isoformat(),
        "received_at":e.received_at.astimezone(timezone.utc).isoformat(),"source_service":e.source_service,"action":e.action,
        "outcome":e.outcome.value,"severity":e.severity.value,"actor_type":e.actor_type.value,"actor_id":e.actor_id,
        "resource_type":e.resource_type,"resource_id":e.resource_id,"correlation_id":e.correlation_id,
        "client_ip":e.client_ip,"metadata":e.metadata,"previous_hash":prev}
        return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False)
    @staticmethod
    def _row(r)->AuditEvent:
        meta=r[14]
        if hasattr(meta,"read"): meta=meta.read()
        return AuditEvent(r[1],r[2],r[3],r[4],r[5],AuditOutcome(r[6]),AuditSeverity(r[7]),ActorType(r[8]),
            r[9],r[10],r[11],r[12],r[13],json.loads(meta or "{}"),r[0],r[15],r[16])
    async def append(self,e):
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cur:
                    await cur.execute("SELECT sequence_no,event_hash FROM audit_chain_head WHERE chain_id=1 FOR UPDATE")
                    head=await cur.fetchone(); seq=head[0]+1; prev=head[1]
                    await cur.execute("SELECT sequence_no,event_id,occurred_at,received_at,source_service,action,outcome,severity,actor_type,actor_id,resource_type,resource_id,correlation_id,client_ip,metadata_json,previous_hash,event_hash FROM audit_events WHERE event_id=:id",id=e.event_id)
                    existing=await cur.fetchone()
                    if existing: await conn.rollback(); return self._row(existing),False
                    digest=hashlib.sha256(self._canonical(e,seq,prev).encode()).hexdigest()
                    sql="""INSERT INTO audit_events(sequence_no,event_id,occurred_at,received_at,source_service,action,outcome,severity,actor_type,actor_id,resource_type,resource_id,correlation_id,client_ip,metadata_json,previous_hash,event_hash) VALUES(:seq,:eid,:occ,:recv,:src,:act,:out,:sev,:atype,:aid,:rtype,:rid,:corr,:ip,:meta,:prev,:hash)"""
                    await cur.execute(sql,seq=seq,eid=e.event_id,occ=e.occurred_at,recv=e.received_at,src=e.source_service,act=e.action,out=e.outcome.value,sev=e.severity.value,atype=e.actor_type.value,aid=e.actor_id,rtype=e.resource_type,rid=e.resource_id,corr=e.correlation_id,ip=e.client_ip,meta=json.dumps(e.metadata,ensure_ascii=False,separators=(",",":")),prev=prev,hash=digest)
                    await cur.execute("UPDATE audit_chain_head SET sequence_no=:seq,event_hash=:hash,updated_at=SYSTIMESTAMP WHERE chain_id=1",seq=seq,hash=digest)
                    await conn.commit()
                    return AuditEvent(e.event_id,e.occurred_at,e.received_at,e.source_service,e.action,e.outcome,e.severity,e.actor_type,e.actor_id,e.resource_type,e.resource_id,e.correlation_id,e.client_ip,e.metadata,seq,prev,digest),True
        except oracledb.IntegrityError as ex: raise AuditConflict(e.event_id) from ex
        except oracledb.Error as ex: raise RepositoryUnavailable("Oracle operation failed") from ex
    async def get(self,event_id):
        sql="SELECT sequence_no,event_id,occurred_at,received_at,source_service,action,outcome,severity,actor_type,actor_id,resource_type,resource_id,correlation_id,client_ip,metadata_json,previous_hash,event_hash FROM audit_events WHERE event_id=:id"
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur: await cur.execute(sql,id=event_id); r=await cur.fetchone(); return self._row(r) if r else None
    async def search(self,f:AuditFilter):
        clauses=[]; binds={"offset":f.offset,"limit":f.limit}
        for field,val in (("actor_id",f.actor_id),("source_service",f.source_service),("action",f.action),("resource_type",f.resource_type),("resource_id",f.resource_id),("severity",f.severity)):
            if val is not None: clauses.append(f"{field}=:{field}"); binds[field]=val
        if f.from_time: clauses.append("occurred_at>=:from_time"); binds["from_time"]=f.from_time
        if f.to_time: clauses.append("occurred_at<=:to_time"); binds["to_time"]=f.to_time
        where=(" WHERE "+" AND ".join(clauses)) if clauses else ""
        cols="sequence_no,event_id,occurred_at,received_at,source_service,action,outcome,severity,actor_type,actor_id,resource_type,resource_id,correlation_id,client_ip,metadata_json,previous_hash,event_hash"
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT COUNT(*) FROM audit_events"+where,**{k:v for k,v in binds.items() if k not in ('offset','limit')}); total=(await cur.fetchone())[0]
                await cur.execute(f"SELECT {cols} FROM audit_events{where} ORDER BY sequence_no DESC OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY",**binds)
                rows=await cur.fetchall(); return [self._row(r) for r in rows],total
    async def ping(self):
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cur: await cur.execute("SELECT 1 FROM dual"); return (await cur.fetchone())[0]==1
        except oracledb.Error: return False
