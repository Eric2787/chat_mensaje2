#!/usr/bin/env python3
import os,oracledb
password=os.environ.get('ORACLE_PASSWORD')
if not password or password=='CHANGE_ME': raise SystemExit('Configure ORACLE_PASSWORD in the environment')
dsn=f"{os.environ['ORACLE_HOST']}:{os.environ.get('ORACLE_PORT','1521')}/{os.environ['ORACLE_SERVICE_NAME']}"
with oracledb.connect(user=os.environ['ORACLE_USER'],password=password,dsn=dsn) as c:
 with c.cursor() as cur: cur.execute("SELECT banner FROM v$version WHERE banner LIKE 'Oracle%'"); print(cur.fetchone()[0])
