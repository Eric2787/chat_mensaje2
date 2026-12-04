from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

@dataclass(frozen=True, slots=True)
class CreateMessageCommand:
    conversation_id: UUID
    sender_id: UUID
    content: str
    reply_to_message_id: UUID | None = None

@dataclass(frozen=True, slots=True)
class UpdateMessageCommand:
    message_id: UUID
    actor_id: UUID
    content: str
    expected_version: int

@dataclass(frozen=True, slots=True)
class MessageDTO:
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
