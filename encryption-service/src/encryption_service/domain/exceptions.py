class EncryptionError(Exception):
    """Base exception for the bounded context."""
class InvalidCiphertextError(EncryptionError):
    """Ciphertext authentication failed or envelope is malformed."""
class KeyUnavailableError(EncryptionError):
    """Required key material is unavailable."""
class PayloadTooLargeError(EncryptionError):
    """Payload exceeds configured limit."""
