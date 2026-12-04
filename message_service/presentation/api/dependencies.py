"""Presentation dependencies. Authentication is performed by the existing gateway."""
from typing import Annotated
from uuid import UUID
from fastapi import Header, HTTPException, Request


def current_user_id(x_user_id: Annotated[str | None, Header()] = None) -> UUID:
    """Accept identity only from the trusted gateway-injected header."""
    if not x_user_id:
        raise HTTPException(401, "Missing trusted identity header")
    try:
        return UUID(x_user_id)
    except ValueError as exc:
        raise HTTPException(401, "Invalid identity header") from exc


def get_create_use_case(request: Request):
    return request.app.state.create_message


def get_update_use_case(request: Request):
    return request.app.state.update_message


def get_delete_use_case(request: Request):
    return request.app.state.delete_message


def get_list_use_case(request: Request):
    return request.app.state.list_messages
