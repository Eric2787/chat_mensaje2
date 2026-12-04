import pytest
from domain.value_objects.message_content import MessageContent
def test_normalizes_content(): assert MessageContent(" hello ").value=="hello"
@pytest.mark.parametrize("value",["","   ","a\x00b"])
def test_rejects_invalid(value):
    with pytest.raises(ValueError): MessageContent(value)
