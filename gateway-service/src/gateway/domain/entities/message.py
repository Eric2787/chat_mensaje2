from dataclasses import dataclass


@dataclass
class Message:
    sender_id: str
    recipient_id: str | None
    content: str
    message_id: str | None = None
    conversation_id: str | None = None
    sender_username: str | None = None
    created_at: str | None = None
    version: int = 1
    encryption_key_id: str | None = None
