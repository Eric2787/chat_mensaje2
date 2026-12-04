"""Message aggregate."""
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

class MessageStatus(StrEnum):
    SENT="SENT"
    EDITED="EDITED"
    DELETED="DELETED"

@dataclass(slots=True)
class Message:
    """Message aggregate owned by Message Service."""
    id: UUID
    conversation_id: UUID
    sender_id: UUID
    encrypted_content: str
    encryption_key_id: str
    status: MessageStatus
    created_at: datetime
    updated_at: datetime | None = None
    reply_to_message_id: UUID | None = None
    version: int = 1

    def mark_edited(self, encrypted_content: str, key_id: str, at: datetime) -> None:
        if self.status == MessageStatus.DELETED:
            raise ValueError("Deleted messages cannot be edited")
        self.encrypted_content = encrypted_content
        self.encryption_key_id = key_id
        self.status = MessageStatus.EDITED
        self.updated_at = at
        self.version += 1

    def soft_delete(self, at: datetime) -> None:
        if self.status == MessageStatus.DELETED:
            return
        self.encrypted_content = ""
        self.status = MessageStatus.DELETED
        self.updated_at = at
        self.version += 1
