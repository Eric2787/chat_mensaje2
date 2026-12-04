import hashlib
import hmac
import time
from dataclasses import dataclass
from fastapi import Header
from config.settings import Settings


@dataclass(frozen=True, slots=True)
class Principal:
    id: str
    roles: frozenset[str]


class Unauthorized(Exception):
    pass


class Forbidden(Exception):
    pass


class Security:
    def __init__(self, settings: Settings):
        self.s = settings

    async def ingestion(self, x_audit_api_key: str = Header(...)):
        if not hmac.compare_digest(
            x_audit_api_key, self.s.ingest_api_key.get_secret_value()
        ):
            raise Unauthorized("invalid service credential")

    async def reader(
        self,
        x_principal_id: str | None = Header(default=None),
        x_roles: str | None = Header(default=None),
        x_request_timestamp: str | None = Header(default=None),
        x_gateway_signature: str | None = Header(default=None),
        x_audit_api_key: str | None = Header(default=None),
    ):
        if x_audit_api_key is not None:
            if hmac.compare_digest(
                x_audit_api_key, self.s.ingest_api_key.get_secret_value()
            ):
                return Principal("service-reader", frozenset({"audit_reader"}))
            raise Unauthorized("invalid service credential")

        if not (x_principal_id and x_roles and x_request_timestamp and x_gateway_signature):
            raise Unauthorized("missing gateway assertion")

        try:
            ts = int(x_request_timestamp)
        except ValueError as ex:
            raise Unauthorized("invalid timestamp") from ex
        if abs(int(time.time()) - ts) > self.s.signature_tolerance_seconds:
            raise Unauthorized("expired gateway assertion")
        payload = f"{x_principal_id}\n{x_roles}\n{x_request_timestamp}".encode()
        expected = hmac.new(
            self.s.gateway_hmac_secret.get_secret_value().encode(),
            payload,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, x_gateway_signature):
            raise Unauthorized("invalid gateway assertion")
        roles = frozenset(r.strip() for r in x_roles.split(",") if r.strip())
        if not roles.intersection({"audit_reader", "audit_admin"}):
            raise Forbidden("audit_reader role required")
        return Principal(x_principal_id, roles)
