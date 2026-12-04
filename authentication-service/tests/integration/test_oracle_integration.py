import os,pytest
pytestmark=pytest.mark.oracle
@pytest.mark.skipif(os.getenv('RUN_ORACLE_TESTS')!='1',reason='Requires Oracle 19c and RUN_ORACLE_TESTS=1')
def test_oracle_connection():
 import oracledb
 c=oracledb.connect(user=os.environ['ORACLE_USER'],password=os.environ['ORACLE_PASSWORD'],dsn=f"{os.environ['ORACLE_HOST']}:{os.environ.get('ORACLE_PORT','1521')}/{os.environ['ORACLE_SERVICE_NAME']}")
 with c.cursor() as cur: cur.execute('SELECT 1 FROM DUAL'); assert cur.fetchone()[0]==1
 c.close()
