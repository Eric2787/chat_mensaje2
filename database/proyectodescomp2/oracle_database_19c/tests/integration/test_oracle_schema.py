"""Ejecutar solo con RUN_ORACLE_INTEGRATION=1 y un esquema efímero."""
import os
import pytest
oracledb = pytest.importorskip('oracledb')
pytestmark = pytest.mark.skipif(os.getenv('RUN_ORACLE_INTEGRATION')!='1', reason='Oracle no configurado')

def test_oracle_19c_connection():
    with oracledb.connect(user=os.environ['ORACLE_USER'], password=os.environ['ORACLE_PASSWORD'], dsn=os.environ['ORACLE_DSN']) as con:
        with con.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM user_tables WHERE table_name='USERS'")
            assert cur.fetchone()[0]==1

def test_file_security_package():
    with oracledb.connect(user=os.environ['ORACLE_USER'], password=os.environ['ORACLE_PASSWORD'], dsn=os.environ['ORACLE_DSN']) as con:
        with con.cursor() as cur:
            result=cur.callfunc('PKG_FILE_SECURITY.IS_EXTENSION_ALLOWED', int, ['pdf'])
            assert result==1
