import hashlib
import hmac
import time
from fastapi import Header, HTTPException, Request

def require_admin(request: Request, x_api_key: str = Header(...)) -> None:
    expected=request.app.state.settings.admin_api_key.get_secret_value()
    if not hmac.compare_digest(expected.encode(), x_api_key.encode()):
        raise HTTPException(401, "invalid administrative credentials")

def validate_heartbeat_signature(request: Request, service_name: str, timestamp: str, signature: str) -> None:
    try: unix_time=int(timestamp)
    except ValueError as exc: raise HTTPException(401,"invalid timestamp") from exc
    if abs(int(time.time())-unix_time)>30: raise HTTPException(401,"expired request")
    message=f"{service_name}.{timestamp}.".encode()+request.state.raw_body
    secret=request.app.state.settings.heartbeat_secret.get_secret_value().encode()
    expected=hmac.new(secret,message,hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,signature): raise HTTPException(401,"invalid signature")
