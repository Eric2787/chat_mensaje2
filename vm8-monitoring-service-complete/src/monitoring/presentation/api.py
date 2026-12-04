from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from monitoring.application.dtos import AlertResponse, HeartbeatRequest, HistoryResponse, ServiceResponse, SystemStatusResponse
from monitoring.domain.exceptions import ServiceNotFound
from monitoring.presentation.security import require_admin, validate_heartbeat_signature
router=APIRouter()
def serialize(s): return ServiceResponse(service_name=s.service_name,status=s.status,last_check_at=s.last_check_at,last_heartbeat_at=s.last_heartbeat_at,response_time_ms=s.response_time_ms,consecutive_failures=s.consecutive_failures,detail=s.detail)
@router.get("/health")
async def health(): return {"status":"UP","service":"monitoring-service"}
@router.get("/services",response_model=SystemStatusResponse)
async def services(r:Request):
    overall,items=await r.app.state.use_cases.system_status();return SystemStatusResponse(overall_status=overall,generated_at=datetime.now(timezone.utc),services=[serialize(x) for x in items])
@router.get("/services/{service_name}",response_model=ServiceResponse)
async def service(service_name:str,r:Request):
    item=await r.app.state.use_cases.repository.get_snapshot(service_name)
    if not item: raise HTTPException(404,"service not found")
    return serialize(item)
@router.post("/heartbeat",response_model=ServiceResponse,status_code=202)
async def heartbeat(body:HeartbeatRequest,r:Request,x_service_name:str=Header(...),x_timestamp:str=Header(...),x_signature:str=Header(...)):
    if x_service_name!=body.service_name: raise HTTPException(400,"header/body service mismatch")
    validate_heartbeat_signature(r,x_service_name,x_timestamp,x_signature)
    try:return serialize(await r.app.state.use_cases.register_heartbeat(body.service_name,body.instance_id,body.occurred_at,body.metadata))
    except ServiceNotFound as exc: raise HTTPException(404,"service not registered") from exc
@router.get("/alerts",response_model=list[AlertResponse])
async def alerts(r:Request,only_open:bool=True,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),_:None=Depends(require_admin)):
    return await r.app.state.use_cases.repository.list_alerts(only_open,limit,offset)
@router.get("/status/history",response_model=list[HistoryResponse])
async def history(r:Request,service_name:str|None=None,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),_:None=Depends(require_admin)):
    return await r.app.state.use_cases.repository.list_history(service_name,limit,offset)
@router.post("/admin/checks/{service_name}",response_model=ServiceResponse,dependencies=[Depends(require_admin)])
async def force_check(service_name:str,r:Request):
    try:return serialize(await r.app.state.use_cases.check_service(service_name))
    except ServiceNotFound as exc:raise HTTPException(404,"service not found") from exc
