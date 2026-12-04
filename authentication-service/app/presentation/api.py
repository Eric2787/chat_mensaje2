"""FastAPI routes and dependency-based authorization."""
from datetime import datetime, timezone
import hmac
from uuid import UUID, uuid4

import httpx
from fastapi import APIRouter, Depends, Header, Request

from app.domain.models import (
    AuthenticationError,
    AuthorizationError,
    RoleName,
    UserStatus,
)
from .schemas import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResetConfirm,
    ResetRequest,
    RoleRequest,
    StatusRequest,
    ValidateTokenRequest,
)

GENERAL_CONVERSATION_ID = "00000000-0000-0000-0000-000000000001"


def cid(request: Request) -> str:
    return request.state.correlation_id


def auth_claims(request: Request, authorization: str = Header(...)):
    if not authorization.startswith("Bearer "):
        raise AuthorizationError("Bearer token required")
    return request.app.state.tokens.decode_access(authorization[7:])


def admin_claims(claims=Depends(auth_claims)):
    if "ADMIN" not in claims.get("roles", []):
        raise AuthorizationError("Administrator role required")
    return claims


def user_json(u) -> dict:
    return {
        "user_id": str(u.user_id),
        "username": u.username,
        "email": u.email,
        "status": u.status.value,
        "roles": sorted(r.value for r in u.roles),
        "created_at": u.created_at,
    }


def _sync_user_profile(request: Request, user) -> None:
    settings = getattr(request.app.state, "settings", None)
    if not settings or not settings.user_service_url:
        return
    try:
        httpx.post(
            f"{settings.user_service_url.rstrip('/')}/api/v1/users",
            json={
                "user_id": str(user.user_id),
                "username": user.username,
                "email": user.email,
                "display_name": user.username,
                "status": user.status.value,
            },
            timeout=2.0,
        )
    except Exception:
        pass


def _emit_audit(
    request: Request,
    action: str,
    outcome: str,
    actor_id: str | None,
    correlation_id: str,
    metadata: dict | None = None,
) -> None:
    settings = getattr(request.app.state, "settings", None)
    if not settings or not settings.audit_service_url:
        return
    try:
        httpx.post(
            f"{settings.audit_service_url.rstrip('/')}/v1/audit/events",
            json={
                "event_id": str(uuid4()),
                "occurred_at": datetime.now(timezone.utc).isoformat(),
                "source_service": "authentication-service",
                "action": action,
                "outcome": outcome,
                "severity": "INFO" if outcome == "SUCCESS" else "WARNING",
                "actor": {
                    "type": "USER" if actor_id else "ANONYMOUS",
                    "id": actor_id,
                },
                "resource": {"type": "USER", "id": actor_id} if actor_id else None,
                "correlation_id": correlation_id,
                "metadata": metadata or {},
            },
            headers={"X-Audit-Api-Key": settings.audit_api_key},
            timeout=2.0,
        )
    except Exception:
        pass


def build_router() -> APIRouter:
    r = APIRouter()

    @r.post("/api/v1/auth/register", status_code=201)
    def register(b: RegisterRequest, request: Request):
        user = request.app.state.auth.register(
            b.username, b.email, b.password, b.password_confirmation, cid(request)
        )
        _sync_user_profile(request, user)
        _emit_audit(
            request,
            "auth.register",
            "SUCCESS",
            str(user.user_id),
            cid(request),
            {"username": user.username},
        )
        return user_json(user)

    @r.post("/api/v1/auth/login")
    def login(b: LoginRequest, request: Request):
        res = request.app.state.auth.login(
            b.identifier,
            b.password,
            cid(request),
            request.client.host if request.client else None,
            request.headers.get("user-agent"),
        )
        claims = request.app.state.tokens.decode_access(res["access_token"])
        user = request.app.state.auth.me(UUID(claims["sub"]))
        _sync_user_profile(request, user)
        _emit_audit(
            request,
            "auth.login",
            "SUCCESS",
            str(user.user_id),
            cid(request),
            {"username": user.username},
        )
        return res | {"user_id": str(user.user_id), "username": user.username}

    @r.post("/validate")
    def validate_token(b: ValidateTokenRequest, request: Request):
        claims = request.app.state.tokens.decode_access(b.token)
        user = request.app.state.auth.me(UUID(claims["sub"]))
        if user.status != UserStatus.ACTIVE:
            raise AuthenticationError("User is not active")
        return {
            "valid": True,
            "user_id": str(user.user_id),
            "username": user.username,
            "roles": sorted(rv.value for rv in user.roles),
        }

    @r.post("/api/v1/auth/verify")
    def verify_bearer(request: Request, c=Depends(auth_claims)):
        user = request.app.state.auth.me(UUID(c["sub"]))
        if user.status != UserStatus.ACTIVE:
            raise AuthenticationError("User is not active")
        return {
            "valid": True,
            "user_id": str(user.user_id),
            "sub": str(user.user_id),
            "username": user.username,
            "roles": sorted(rv.value for rv in user.roles),
            "scopes": ["history:read", "history:write"],
        }

    @r.post("/api/v1/auth/verify-service")
    def verify_service(request: Request, x_service_token: str = Header(...)):
        expected = request.app.state.settings.service_auth_token
        if not hmac.compare_digest(x_service_token.strip(), expected):
            raise AuthenticationError("Invalid service token")
        return {
            "service_id": "internal-service",
            "sub": "internal-service",
            "roles": ["SERVICE"],
            "scopes": ["history:read", "history:write"],
        }

    @r.get("/api/v1/auth/conversations/{conversation_id}/access/{user_id}")
    def conversation_access(conversation_id: str, user_id: str, request: Request):
        if conversation_id == GENERAL_CONVERSATION_ID:
            return {"allowed": True}
        settings = request.app.state.settings
        try:
            resp = httpx.get(
                f"{settings.user_service_url.rstrip('/')}/api/v1/conversations/{conversation_id}/access/{user_id}",
                timeout=2.0,
            )
            if resp.status_code == 200:
                return {"allowed": bool(resp.json().get("allowed", False))}
        except Exception:
            pass
        try:
            user = request.app.state.auth.me(UUID(user_id))
            return {"allowed": user.status == UserStatus.ACTIVE}
        except Exception:
            return {"allowed": False}

    @r.post("/api/v1/auth/refresh")
    def refresh(b: RefreshRequest, request: Request):
        return request.app.state.auth.refresh(b.refresh_token, cid(request))

    @r.post("/api/v1/auth/logout", status_code=204)
    def logout(request: Request, c=Depends(auth_claims)):
        request.app.state.auth.logout(UUID(c["sub"]), UUID(c["sid"]), cid(request))

    @r.post("/api/v1/auth/logout-all")
    def logout_all(request: Request, c=Depends(auth_claims)):
        return {
            "revoked_sessions": request.app.state.auth.logout_all(
                UUID(c["sub"]), cid(request)
            )
        }

    @r.get("/api/v1/auth/me")
    def me(request: Request, c=Depends(auth_claims)):
        return user_json(request.app.state.auth.me(UUID(c["sub"]))) | {
            "session_id": c["sid"]
        }

    @r.post("/api/v1/auth/change-password")
    def change(
        b: ChangePasswordRequest, request: Request, c=Depends(auth_claims)
    ):
        return {
            "message": "La contraseña fue actualizada.",
            "revoked_sessions": request.app.state.auth.change_password(
                UUID(c["sub"]),
                b.current_password,
                b.new_password,
                b.new_password_confirmation,
                cid(request),
            ),
        }

    @r.post("/api/v1/auth/password-reset/request", status_code=202)
    def reset_request(b: ResetRequest):
        return {
            "message": "Si la cuenta existe y puede recuperarse, se generaron instrucciones de restablecimiento."
        }

    @r.post("/api/v1/auth/password-reset/confirm", status_code=501)
    def reset_confirm(b: ResetConfirm):
        return {
            "error": {
                "code": "DELIVERY_CHANNEL_NOT_CONFIGURED",
                "message": "El canal de recuperación simulado no está habilitado.",
            }
        }

    @r.get("/api/v1/auth/sessions")
    def sessions(request: Request, c=Depends(auth_claims)):
        return {
            "items": [
                {
                    "session_id": str(s.session_id),
                    "current": str(s.session_id) == c["sid"],
                    "issued_at": s.issued_at,
                    "expires_at": s.expires_at,
                    "revoked_at": s.revoked_at,
                    "ip_address": s.ip_address,
                    "user_agent": s.user_agent,
                }
                for s in request.app.state.auth.sessions(UUID(c["sub"]))
            ]
        }

    @r.delete("/api/v1/auth/sessions/{session_id}", status_code=204)
    def revoke(session_id: UUID, request: Request, c=Depends(auth_claims)):
        request.app.state.auth.revoke_session(
            UUID(c["sub"]), session_id, cid(request)
        )

    @r.get("/api/v1/admin/users")
    def users(
        request: Request,
        page: int = 1,
        page_size: int = 20,
        c=Depends(admin_claims),
    ):
        items, total = request.app.state.admin.list_users(page, min(page_size, 100))
        return {
            "items": [user_json(x) for x in items],
            "page": page,
            "page_size": page_size,
            "total": total,
        }

    @r.get("/api/v1/admin/users/{user_id}")
    def get_user(user_id: UUID, request: Request, c=Depends(admin_claims)):
        return user_json(request.app.state.admin.get_user(user_id))

    @r.patch("/api/v1/admin/users/{user_id}/status")
    def set_status(
        user_id: UUID,
        b: StatusRequest,
        request: Request,
        c=Depends(admin_claims),
    ):
        return user_json(
            request.app.state.admin.status(
                UUID(c["sub"]), user_id, UserStatus(b.status), b.reason, cid(request)
            )
        )

    @r.post("/api/v1/admin/users/{user_id}/roles", status_code=201)
    def add_role(
        user_id: UUID, b: RoleRequest, request: Request, c=Depends(admin_claims)
    ):
        return user_json(
            request.app.state.admin.add_role(
                user_id, RoleName(b.role_name), cid(request)
            )
        )

    @r.delete("/api/v1/admin/users/{user_id}/roles/{role_name}", status_code=204)
    def remove_role(
        user_id: UUID,
        role_name: RoleName,
        request: Request,
        c=Depends(admin_claims),
    ):
        request.app.state.admin.remove_role(user_id, role_name, cid(request))

    @r.get("/api/v1/admin/auth-events")
    def events(
        request: Request,
        page: int = 1,
        page_size: int = 50,
        c=Depends(admin_claims),
    ):
        items, total = request.app.state.admin.events(page, min(page_size, 100))
        return {
            "items": [
                {
                    "event_type": e.event_type,
                    "result": e.result,
                    "occurred_at": e.occurred_at,
                    "correlation_id": e.correlation_id,
                    "user_id": str(e.user_id) if e.user_id else None,
                    "session_id": str(e.session_id) if e.session_id else None,
                    "ip_address": e.ip_address,
                    "failure_code": e.failure_code,
                }
                for e in items
            ],
            "total": total,
        }

    @r.get("/health")
    def health():
        return {"status": "UP", "service": "authentication-service"}

    @r.get("/health/live")
    def live():
        return {"status": "alive", "service": "authentication-service"}

    @r.get("/health/ready")
    def ready(request: Request):
        ok = request.app.state.pool.ping()
        return {
            "status": "ready" if ok else "not-ready",
            "checks": {
                "database": "up" if ok else "down",
                "signing_key": "loaded",
            },
        }

    @r.get("/.well-known/jwks.json")
    def jwks(request: Request):
        return request.app.state.tokens.jwks()

    return r
