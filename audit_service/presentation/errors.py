import uuid
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse
from domain.exceptions import AuditConflict,AuditEventNotFound,InvalidAuditEvent,RepositoryUnavailable
from presentation.security import Forbidden,Unauthorized
def install_error_handlers(app:FastAPI):
    def body(code,msg,req): return {"code":code,"message":msg,"request_id":getattr(req.state,"request_id",None)}
    @app.exception_handler(AuditEventNotFound)
    async def not_found(req,exc): return JSONResponse(status_code=404,content=body("AUDIT_NOT_FOUND","Audit event not found",req))
    @app.exception_handler(InvalidAuditEvent)
    async def invalid(req,exc): return JSONResponse(status_code=422,content=body("INVALID_AUDIT_EVENT",str(exc),req))
    @app.exception_handler(AuditConflict)
    async def conflict(req,exc): return JSONResponse(status_code=409,content=body("AUDIT_CONFLICT","Conflicting audit event",req))
    @app.exception_handler(RepositoryUnavailable)
    async def unavailable(req,exc): return JSONResponse(status_code=503,content=body("AUDIT_STORAGE_UNAVAILABLE","Audit storage unavailable",req))
    @app.exception_handler(Unauthorized)
    async def unauth(req,exc): return JSONResponse(status_code=401,content=body("UNAUTHORIZED",str(exc),req))
    @app.exception_handler(Forbidden)
    async def forbidden(req,exc): return JSONResponse(status_code=403,content=body("FORBIDDEN",str(exc),req))
