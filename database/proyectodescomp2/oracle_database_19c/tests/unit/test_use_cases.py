from pathlib import Path
from domain.entities import MigrationState, SchemaVersion
from domain.exceptions import MigrationIntegrityError
from application.use_cases import ApplyPendingMigrations

class FakeRepository:
    def __init__(self, current=None): self.current=current; self.executed=[]
    def find(self, version): return self.current
    def list_versions(self): return []
    def execute_script(self, version, description, checksum, script): self.executed.append(version)

def test_applies_pending_migration(tmp_path: Path):
    (tmp_path/'001_test.sql').write_text('CREATE TABLE x(id NUMBER);', encoding='utf-8')
    repo=FakeRepository()
    applied, skipped=ApplyPendingMigrations(repo,tmp_path).execute()
    assert applied==['001_test'] and skipped==[] and repo.executed==['001_test']

def test_detects_modified_applied_migration(tmp_path: Path):
    (tmp_path/'001_test.sql').write_text('changed', encoding='utf-8')
    repo=FakeRepository(SchemaVersion('001_test','test','0'*64,MigrationState.APPLIED))
    try: ApplyPendingMigrations(repo,tmp_path).execute()
    except MigrationIntegrityError: pass
    else: raise AssertionError('Debió detectar alteración')
