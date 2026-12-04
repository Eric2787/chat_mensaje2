from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Header, Query, Response

from application.dtos.message_dto import CreateMessageCommand, UpdateMessageCommand
from application.use_cases.message_use_cases import (
    CreateMessage,
    DeleteMessage,
    ListConversationMessages,
    UpdateMessage,
)
from presentation.api.dependencies import (
    current_user_id,
    get_create_use_case,
    get_delete_use_case,
    get_list_use_case,
    get_update_use_case,
)
from presentation.schemas.message_models import (
    CreateMessageRequest,
    DecryptedMessageResponse,
    MessageListResponse,
    MessageResponse,
    UpdateMessageRequest,
)

router = APIRouter(prefix="/v1/messages", tags=["messages"])


@router.get("", response_model=MessageListResponse)
async def list_messages(
    user: Annotated[UUID, Depends(current_user_id)],
    uc: Annotated[ListConversationMessages, Depends(get_list_use_case)],
    conversation_id: UUID = Query(...),
    limit: int = Query(default=50, ge=1, le=200),
    before_id: UUID | None = Query(default=None),
):
    items = await uc.execute(conversation_id, limit, before_id)
    return MessageListResponse(
        conversation_id=conversation_id,
        items=[DecryptedMessageResponse(**item) for item in items],
        total=len(items),
    )


@router.post("", response_model=MessageResponse, status_code=201)
async def create(
    body: CreateMessageRequest,
    user: Annotated[UUID, Depends(current_user_id)],
    uc: Annotated[CreateMessage, Depends(get_create_use_case)],
):
    return await uc.execute(
        CreateMessageCommand(
            body.conversation_id, user, body.content, body.reply_to_message_id
        )
    )


@router.patch("/{message_id}", response_model=MessageResponse)
async def update(
    message_id: UUID,
    body: UpdateMessageRequest,
    user: Annotated[UUID, Depends(current_user_id)],
    uc: Annotated[UpdateMessage, Depends(get_update_use_case)],
):
    return await uc.execute(
        UpdateMessageCommand(message_id, user, body.content, body.expected_version)
    )


@router.delete("/{message_id}", status_code=204)
async def delete(
    message_id: UUID,
    user: Annotated[UUID, Depends(current_user_id)],
    expected_version: Annotated[int, Header(alias="If-Match-Version")],
    uc: Annotated[DeleteMessage, Depends(get_delete_use_case)],
):
    await uc.execute(message_id, user, expected_version)
    return Response(status_code=204)
