from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


class CreateMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: UUID
    content: str = Field(min_length=1, max_length=4000)
    reply_to_message_id: UUID | None = None

    @field_validator("content")
    @classmethod
    def no_nul(cls, v: str) -> str:
        if "\x00" in v:
            raise ValueError("null characters are forbidden")
        return v


class UpdateMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=4000)
    expected_version: int = Field(ge=1)


class MessageResponse(BaseModel):
    id: UUID
    conversation_id: UUID
    sender_id: UUID
    encrypted_content: str
    encryption_key_id: str
    status: str
    created_at: datetime
    updated_at: datetime | None
    reply_to_message_id: UUID | None
    version: int


class DecryptedMessageResponse(MessageResponse):
    content: str


class MessageListResponse(BaseModel):
    conversation_id: UUID
    items: list[DecryptedMessageResponse]
    total: int
