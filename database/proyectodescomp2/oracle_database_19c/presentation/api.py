from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from hmac import compare_digest
from application.dtos import ApplyMigrationsResponse, HealthResponse, MigrationResponse
from domain.exceptions import DatabaseSubsystemError

router = APIRouter(prefix="/v1/database", tags=["oracle-database"])

def require_admin(request: Request, x_admin_api_key: str = Header(...)) -> None:
    expected = request.app.state.settings.admin_api_key.get_secret_value()
    if not compare_digest(x_admin_api_key, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credencial administrativa inválida")

@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    try:
        _, version = request.app.state.health.execute()
        return HealthResponse(status="healthy", database_version=version)
    except DatabaseSubsystemError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

@router.get("/migrations", response_model=list[MigrationResponse], dependencies=[Depends(require_admin)])
def migrations(request: Request) -> list[MigrationResponse]:
    return [MigrationResponse(**vars(item)) for item in request.app.state.list_versions.execute()]

@router.post("/migrations/apply", response_model=ApplyMigrationsResponse,
             dependencies=[Depends(require_admin)])
def apply_migrations(request: Request) -> ApplyMigrationsResponse:
    try:
        applied, skipped = request.app.state.apply_migrations.execute()
        return ApplyMigrationsResponse(applied=applied, skipped=skipped)
    except DatabaseSubsystemError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
