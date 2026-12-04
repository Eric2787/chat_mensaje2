from encryption_service.config import Settings

import oracledb


settings = Settings()

connection = oracledb.connect(
    user=settings.oracle_user,
    password=settings.oracle_password,
    dsn=settings.oracle_dsn,
)

try:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                SYS_CONTEXT('USERENV', 'SESSION_USER'),
                SYS_CONTEXT('USERENV', 'SERVICE_NAME'),
                SYSDATE
            FROM DUAL
            """
        )

        user, service_name, database_time = cursor.fetchone()

        print(f"Usuario conectado: {user}")
        print(f"Servicio Oracle: {service_name}")
        print(f"Fecha de Oracle: {database_time}")
        print("CONEXION ORACLE CORRECTA")
finally:
    connection.close()

