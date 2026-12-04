from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from domain.exceptions import (ConflictError, DomainError, ForbiddenMessageOperation,
                               MessageNotFound)
def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(MessageNotFound)
    async def not_found(_:Request,e:MessageNotFound): return JSONResponse(404,{"code":"MESSAGE_NOT_FOUND","detail":str(e)})
    @app.exception_handler(ForbiddenMessageOperation)
    async def forbidden(_:Request,e:ForbiddenMessageOperation): return JSONResponse(403,{"code":"FORBIDDEN","detail":str(e)})
    @app.exception_handler(ConflictError)
    async def conflict(_:Request,e:ConflictError): return JSONResponse(409,{"code":"VERSION_CONFLICT","detail":str(e)})
    @app.exception_handler(DomainError)
    async def domain(_:Request,e:DomainError): return JSONResponse(422,{"code":"DOMAIN_ERROR","detail":str(e)})
