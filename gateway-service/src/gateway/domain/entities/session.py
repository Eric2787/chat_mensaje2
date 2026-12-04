from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class Session:
    user_id: str
    connection_id: str
    username: str | None = None
    connected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
