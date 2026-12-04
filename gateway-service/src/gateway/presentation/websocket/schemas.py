from typing import Literal

from pydantic import BaseModel, Field


class SendMessageRequest(BaseModel):
    type: Literal["send_message"]
    to: str | None = Field(default=None, min_length=1, max_length=64)
    content: str = Field(min_length=1, max_length=4000)