"""Correlation, size limiting and security headers."""
from uuid import uuid4
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
class SecurityMiddleware(BaseHTTPMiddleware):
 def __init__(self,app,max_bytes=1048576): super().__init__(app); self.max_bytes=max_bytes
 async def dispatch(self,request,call_next):
  request.state.correlation_id=request.headers.get('X-Correlation-ID',str(uuid4()))[:100]
  if int(request.headers.get('content-length','0') or 0)>self.max_bytes: return JSONResponse({'error':{'code':'REQUEST_TOO_LARGE','message':'Request body too large','correlation_id':request.state.correlation_id}},413)
  response=await call_next(request); response.headers['X-Correlation-ID']=request.state.correlation_id; response.headers['X-Content-Type-Options']='nosniff'; response.headers['X-Frame-Options']='DENY'; response.headers['Referrer-Policy']='no-referrer'; response.headers['Cache-Control']='no-store'; return response
