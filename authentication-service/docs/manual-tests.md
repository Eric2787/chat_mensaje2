# Pruebas manuales para exposición

1. Mostrar `/health/live` y `/health/ready`.
2. Registrar un usuario y demostrar rechazo de duplicado.
3. Iniciar sesión y decodificar los claims sin revelar el token completo.
4. Renovar y comprobar que el refresh anterior detecta reutilización.
5. Fallar cinco logins y mostrar bloqueo de 15 minutos.
6. Cambiar contraseña y comprobar revocación de sesiones.
7. Acceder a administración con USER y mostrar 403; repetir con ADMIN.
8. Apagar Message Service y demostrar que login sigue funcionando.
9. Detener Oracle y mostrar readiness 503 y error controlado.
10. Mostrar JWKS y explicar validación local.
