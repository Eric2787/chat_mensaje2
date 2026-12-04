from datetime import datetime
from typing import Annotated
from fastapi import APIRouter,Depends,Query,Request,Response,status
from application.dtos import CreateAuditEvent
from domain.repositories import AuditFilter
from presentation.schemas import *
def to_response(e):
    return AuditEventResponse(event_id=e.event_id,sequence_no=e.sequence_no,occurred_at=e.occurred_at,received_at=e.received_at,
    source_service=e.source_service,action=e.action,outcome=e.outcome,severity=e.severity,actor=ActorModel(type=e.actor_type,id=e.actor_id),
    resource=ResourceModel(type=e.resource_type,id=e.resource_id) if e.resource_type else None,correlation_id=e.correlation_id,
    client_ip=e.client_ip,metadata=e.metadata,previous_hash=e.previous_hash,event_hash=e.event_hash)
def build_router(record,get_event,search,security):
    r=APIRouter(prefix="/v1/audit",tags=["audit"])
    @r.post("/events",response_model=AuditCreateResponse,status_code=201,dependencies=[Depends(security.ingestion)])
    async def create(body:AuditEventRequest,response:Response):
        dto=CreateAuditEvent(body.event_id,body.occurred_at,body.source_service,body.action,body.outcome,body.severity,body.actor.type,body.actor.id,
        body.resource.type if body.resource else None,body.resource.id if body.resource else None,body.correlation_id,str(body.client_ip) if body.client_ip else None,body.metadata)
        e,created=await record.execute(dto)
        if not created: response.status_code=status.HTTP_200_OK
        return AuditCreateResponse(created=created,event=to_response(e))
    @r.get("/events/{event_id}",response_model=AuditEventResponse,dependencies=[Depends(security.reader)])
    async def by_id(event_id:str): return to_response(await get_event.execute(event_id))
    @r.get("/events",response_model=AuditListResponse,dependencies=[Depends(security.reader)])
    async def list_events(actor_id:str|None=None,source_service:str|None=None,action:str|None=None,resource_type:str|None=None,
        resource_id:str|None=None,severity:str|None=None,from_time:datetime|None=None,to_time:datetime|None=None,
        limit:Annotated[int,Query(ge=1,le=500)]=100,offset:Annotated[int,Query(ge=0,le=1000000)]=0):
        items,total=await search.execute(AuditFilter(actor_id,source_service,action,resource_type,resource_id,severity,from_time,to_time,limit,offset))
        return AuditListResponse(items=[to_response(x) for x in items],total=total,limit=limit,offset=offset)
    return r
