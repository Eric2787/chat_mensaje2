from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, IPvAnyAddress, field_validator
from domain.enums import ActorType, AuditOutcome, AuditSeverity
class ActorModel(BaseModel): type:ActorType; id:str|None=Field(None,max_length=128)
class ResourceModel(BaseModel): type:str=Field(min_length=1,max_length=64,pattern=r"^[A-Z][A-Z0-9_]*$"); id:str|None=Field(None,max_length=128)
class AuditEventRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    event_id:str=Field(min_length=16,max_length=64,pattern=r"^[A-Za-z0-9_-]+$")
    occurred_at:datetime; source_service:str=Field(min_length=2,max_length=64,pattern=r"^[a-z0-9-]+$")
    action:str=Field(min_length=3,max_length=128,pattern=r"^[a-z0-9._-]+$")
    outcome:AuditOutcome; severity:AuditSeverity=AuditSeverity.INFO; actor:ActorModel
    resource:ResourceModel|None=None; correlation_id:str|None=Field(None,max_length=128)
    client_ip:IPvAnyAddress|None=None; metadata:dict[str,Any]=Field(default_factory=dict)
    @field_validator("metadata")
    @classmethod
    def reject_sensitive_keys(cls,v):
        forbidden={"password","token","secret","authorization","cookie","private_key"}
        if any(str(k).lower() in forbidden for k in v): raise ValueError("metadata contains a forbidden sensitive key")
        return v
class AuditEventResponse(BaseModel):
    event_id:str; sequence_no:int; occurred_at:datetime; received_at:datetime; source_service:str; action:str
    outcome:AuditOutcome; severity:AuditSeverity; actor:ActorModel; resource:ResourceModel|None
    correlation_id:str|None; client_ip:str|None; metadata:dict[str,Any]; previous_hash:str; event_hash:str
class AuditCreateResponse(BaseModel): created:bool; event:AuditEventResponse
class AuditListResponse(BaseModel): items:list[AuditEventResponse]; total:int; limit:int; offset:int
class ErrorResponse(BaseModel): code:str; message:str; request_id:str|None=None
