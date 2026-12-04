"""Message content value object."""
from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class MessageContent:
    """Validated plaintext content before delegated encryption."""
    value: str
    max_chars: int = 4000
    def __post_init__(self) -> None:
        normalized = self.value.strip()
        if not normalized:
            raise ValueError("Message content cannot be empty")
        if len(normalized) > self.max_chars:
            raise ValueError(f"Message content exceeds {self.max_chars} characters")
        if "\x00" in normalized:
            raise ValueError("Message content contains a null character")
        object.__setattr__(self, "value", normalized)
