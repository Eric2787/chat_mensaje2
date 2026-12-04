"""Message use cases; orchestration with encryption, history, gateway and audit."""
from datetime import UTC, datetime
from uuid import UUID, uuid4

from application.dtos.message_dto import (
    CreateMessageCommand,
    MessageDTO,
    UpdateMessageCommand,
)
from domain.entities.message import Message, MessageStatus
from domain.exceptions import (
    ConflictError,
    ForbiddenMessageOperation,
    MessageNotFound,
)
from domain.repositories.message_repository import MessageRepository
from domain.services.external_ports import (
    AuditPort,
    EncryptionPort,
    GatewayPublisherPort,
    HistoryPort,
    MembershipPort,
)
from domain.value_objects.message_content import MessageContent


class MessageMapper:
    @staticmethod
    def to_dto(m: Message) -> MessageDTO:
        return MessageDTO(
            m.id,
            m.conversation_id,
            m.sender_id,
            m.encrypted_content,
            m.encryption_key_id,
            m.status.value,
            m.created_at,
            m.updated_at,
            m.reply_to_message_id,
            m.version,
        )


async def _try_decrypt(encryption: EncryptionPort, ciphertext: str, cid: UUID) -> str:
    decrypt_fn = getattr(encryption, "decrypt", None)
    if callable(decrypt_fn) and ciphertext:
        try:
            return await decrypt_fn(ciphertext, cid)
        except Exception:
            return ciphertext
    return ciphertext


class CreateMessage:
    def __init__(
        self,
        repo: MessageRepository,
        encryption: EncryptionPort,
        membership: MembershipPort,
        publisher: GatewayPublisherPort,
        audit: AuditPort,
        max_chars: int = 4000,
        history: HistoryPort | None = None,
    ) -> None:
        self._repo = repo
        self._encryption = encryption
        self._membership = membership
        self._publisher = publisher
        self._audit = audit
        self._max_chars = max_chars
        self._history = history

    async def execute(self, cmd: CreateMessageCommand) -> MessageDTO:
        if not await self._membership.is_participant(
            cmd.sender_id, cmd.conversation_id
        ):
            raise ForbiddenMessageOperation("Sender is not a conversation participant")
        content = MessageContent(cmd.content, self._max_chars)
        encrypted = await self._encryption.encrypt(content.value, cmd.conversation_id)
        now = datetime.now(UTC)
        message = Message(
            uuid4(),
            cmd.conversation_id,
            cmd.sender_id,
            encrypted.ciphertext,
            encrypted.key_id,
            MessageStatus.SENT,
            now,
            reply_to_message_id=cmd.reply_to_message_id,
        )
        await self._repo.add(message)

        if self._history is not None:
            record_event = getattr(self._history, "record_event", None)
            if callable(record_event):
                await record_event(
                    message_id=message.id,
                    conversation_id=message.conversation_id,
                    actor_id=message.sender_id,
                    action="CREATED",
                    previous_content=None,
                    new_content=content.value,
                    is_encrypted=False,
                )

        payload = {
            "message_id": str(message.id),
            "conversation_id": str(message.conversation_id),
            "sender_id": str(message.sender_id),
            "status": message.status.value,
            "created_at": message.created_at.isoformat(),
        }
        await self._publisher.publish("message.created", payload)
        await self._audit.write(
            "MESSAGE_CREATED",
            cmd.sender_id,
            message.id,
            {"conversation_id": str(cmd.conversation_id)},
        )
        return MessageMapper.to_dto(message)


class UpdateMessage:
    def __init__(
        self,
        repo: MessageRepository,
        encryption: EncryptionPort,
        history: HistoryPort,
        publisher: GatewayPublisherPort,
        audit: AuditPort,
        max_chars: int = 4000,
    ) -> None:
        self._repo = repo
        self._encryption = encryption
        self._history = history
        self._publisher = publisher
        self._audit = audit
        self._max_chars = max_chars

    async def execute(self, cmd: UpdateMessageCommand) -> MessageDTO:
        message = await self._repo.get_by_id(cmd.message_id)
        if not message:
            raise MessageNotFound(str(cmd.message_id))
        if message.sender_id != cmd.actor_id:
            raise ForbiddenMessageOperation("Only the sender can edit a message")
        if message.version != cmd.expected_version:
            raise ConflictError("Stale message version")
        content = MessageContent(cmd.content, self._max_chars)
        previous_plain = await _try_decrypt(
            self._encryption, message.encrypted_content, message.conversation_id
        )
        encrypted = await self._encryption.encrypt(
            content.value, message.conversation_id
        )
        old_version = message.version
        message.mark_edited(encrypted.ciphertext, encrypted.key_id, datetime.now(UTC))
        await self._repo.update(message, old_version)

        record_event = getattr(self._history, "record_event", None)
        if callable(record_event):
            await record_event(
                message_id=message.id,
                conversation_id=message.conversation_id,
                actor_id=cmd.actor_id,
                action="MODIFIED",
                previous_content=previous_plain or "(anterior)",
                new_content=content.value,
                is_encrypted=False,
            )
        else:
            await self._history.record_version(
                message.id, message.encrypted_content, old_version
            )

        await self._publisher.publish(
            "message.updated",
            {
                "message_id": str(message.id),
                "conversation_id": str(message.conversation_id),
                "sender_id": str(message.sender_id),
                "content": content.value,
                "version": message.version,
            },
        )
        await self._audit.write(
            "MESSAGE_UPDATED",
            cmd.actor_id,
            message.id,
            {"version": message.version},
        )
        return MessageMapper.to_dto(message)


class DeleteMessage:
    def __init__(
        self,
        repo: MessageRepository,
        history: HistoryPort,
        publisher: GatewayPublisherPort,
        audit: AuditPort,
        encryption: EncryptionPort | None = None,
    ) -> None:
        self._repo = repo
        self._history = history
        self._publisher = publisher
        self._audit = audit
        self._encryption = encryption

    async def execute(
        self, message_id: UUID, actor_id: UUID, expected_version: int
    ) -> None:
        message = await self._repo.get_by_id(message_id)
        if not message:
            raise MessageNotFound(str(message_id))
        if message.sender_id != actor_id:
            raise ForbiddenMessageOperation("Only the sender can delete a message")
        if message.version != expected_version:
            raise ConflictError("Stale message version")

        previous_plain = message.encrypted_content
        if self._encryption is not None:
            previous_plain = await _try_decrypt(
                self._encryption, message.encrypted_content, message.conversation_id
            )

        old_version = message.version
        message.soft_delete(datetime.now(UTC))
        await self._repo.update(message, old_version)

        record_event = getattr(self._history, "record_event", None)
        if callable(record_event):
            await record_event(
                message_id=message.id,
                conversation_id=message.conversation_id,
                actor_id=actor_id,
                action="DELETED",
                previous_content=previous_plain or "(eliminado)",
                new_content="[Mensaje eliminado]",
                is_encrypted=False,
            )
        else:
            await self._history.record_version(
                message.id, message.encrypted_content, old_version
            )

        await self._publisher.publish(
            "message.deleted",
            {
                "message_id": str(message.id),
                "conversation_id": str(message.conversation_id),
                "version": message.version,
            },
        )
        await self._audit.write("MESSAGE_DELETED", actor_id, message.id, {})


class ListConversationMessages:
    def __init__(
        self, repo: MessageRepository, encryption: EncryptionPort
    ) -> None:
        self._repo = repo
        self._encryption = encryption

    async def execute(
        self, conversation_id: UUID, limit: int = 50, before_id: UUID | None = None
    ) -> list[dict]:
        items = await self._repo.list_by_conversation(conversation_id, limit, before_id)
        results: list[dict] = []
        for m in items:
            if m.status == MessageStatus.DELETED:
                plain = "[Mensaje eliminado]"
            else:
                plain = await _try_decrypt(
                    self._encryption, m.encrypted_content, m.conversation_id
                )
            results.append(
                {
                    "id": m.id,
                    "conversation_id": m.conversation_id,
                    "sender_id": m.sender_id,
                    "content": plain,
                    "encrypted_content": m.encrypted_content,
                    "encryption_key_id": m.encryption_key_id,
                    "status": m.status.value,
                    "created_at": m.created_at,
                    "updated_at": m.updated_at,
                    "reply_to_message_id": m.reply_to_message_id,
                    "version": m.version,
                }
            )
        return results
