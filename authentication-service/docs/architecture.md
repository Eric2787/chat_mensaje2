# Arquitectura y seguridad

Domain no depende de frameworks. Application orquesta los casos de uso mediante puertos. Infrastructure implementa Oracle, Argon2id y JWT. Presentation adapta HTTP y Pydantic. Oracle es esencial para mutaciones; Message, History, File y Encryption no lo son.

Los consumidores descargan JWKS, seleccionan `kid`, aceptan solo RS256 y validan `iss`, `aud`, `exp`, `nbf`, `iat`, `sub`, `jti`, `sid` y `roles`. Una caída de Authentication Service no invalida tokens ya emitidos. La revocación local queda diferida hasta su expiración, como máximo 15 minutos con la configuración inicial.

`X-Forwarded-For` no se usa por defecto. Solo debe habilitarse si un proxy confiable elimina cabeceras del cliente y su IP está permitida.
