import pytest
from domain.value_objects import MigrationId, SqlChecksum

def test_valid_values():
    assert MigrationId('001_core_schema').value=='001_core_schema'
    assert SqlChecksum('a'*64).value=='a'*64
@pytest.mark.parametrize('value',['1_bad','../bad','001-BAD'])
def test_invalid_migration_id(value):
    with pytest.raises(ValueError): MigrationId(value)
