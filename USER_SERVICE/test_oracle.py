import oracledb

try:
    connection = oracledb.connect(
        user="USER_SERVICE_USER",
        password="vm6user",
        dsn="192.168.0.76:1521/ORCL19C"
    )

    print("CONEXION EXITOSA")
    connection.close()

except Exception as e:
    print("ERROR:")
    print(e)