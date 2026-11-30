"""Stream XOR untuk pembelajaran: HMAC-SHA256 counter keystream + autentikasi."""
import hashlib
import hmac
import secrets


def derive_key(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)


def xor_stream(data, key, nonce):
    result = bytearray()
    for counter, start in enumerate(range(0, len(data), 32)):
        block = hmac.digest(key, b"stream" + nonce + counter.to_bytes(8, "big"), "sha256")
        result.extend(a ^ b for a, b in zip(data[start:start + 32], block))
    return bytes(result)


def encrypt(text, key):
    return encrypt_bytes(text.encode("utf-8"), key)


def encrypt_bytes(data, key):
    nonce = secrets.token_bytes(16)
    payload = nonce + xor_stream(data, key, nonce)
    return hmac.digest(key, b"tag" + payload, "sha256") + payload


def decrypt(blob, key):
    return decrypt_bytes(blob, key).decode("utf-8")


def decrypt_bytes(blob, key):
    blob = bytes(blob)
    tag, payload = blob[:32], blob[32:]
    if len(payload) < 16 or not hmac.compare_digest(tag, hmac.digest(key, b"tag" + payload, "sha256")):
        raise ValueError("Kunci salah atau data terenkripsi telah berubah.")
    return xor_stream(payload[16:], key, payload[:16])
