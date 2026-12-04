import pytest
from pydantic import ValidationError

from gateway.presentation.websocket.schemas import SendMessageRequest


def test_mensaje_valido():
    req = SendMessageRequest(type="send_message", to="luis", content="hola")
    assert req.to == "luis"


def test_contenido_vacio_se_rechaza():
    with pytest.raises(ValidationError):
        SendMessageRequest(type="send_message", to="luis", content="")

def test_mensaje_sin_destinatario_es_difusion():
    req = SendMessageRequest(type="send_message", content="hola a todos")
    assert req.to is None