"""Bounded XPDF v1 container; metadata and PDF authenticated before parsing."""
import json
import secrets
import struct

from crypto import derive_key, encrypt_bytes, decrypt_bytes
from pdf_database import MAX_PDF_SIZE, validate_pdf

MAGIC = b"XPDF\x01"
MAX_METADATA = 20000
MAX_FILE_SIZE = len(MAGIC) + 16 + 48 + 4 + MAX_METADATA + MAX_PDF_SIZE


def validate_metadata(metadata):
    if (type(metadata) is not dict or set(metadata) != {"name", "description"}
            or type(metadata["name"]) is not str
            or type(metadata["description"]) is not str
            or not metadata["name"].strip() or len(metadata["name"]) > 200
            or len(metadata["description"]) > 4000):
        raise ValueError("Metadata berkas berbagi tidak valid.")


def pack_pdf(data, name, description, password, confirmation):
    if len(password) < 8 or password != confirmation:
        raise ValueError("Password berbagi minimal 8 karakter dan konfirmasi harus sama.")
    validate_pdf(data)
    metadata = dict(name=name, description=description)
    validate_metadata(metadata)
    encoded = json.dumps(metadata, ensure_ascii=False).encode("utf-8")
    if len(encoded) > MAX_METADATA:
        raise ValueError("Metadata terlalu besar.")
    salt = secrets.token_bytes(16)
    payload = struct.pack(">I", len(encoded)) + encoded + data
    return MAGIC + salt + encrypt_bytes(payload, derive_key(password, salt))


def unpack_pdf(blob, password):
    if not 73 <= len(blob) <= MAX_FILE_SIZE or blob[:5] != MAGIC:
        raise ValueError("Format/versi atau ukuran .xpdf tidak valid.")
    # HMAC verification inside decrypt_bytes precedes UTF-8/JSON/PDF parsing.
    payload = decrypt_bytes(blob[21:], derive_key(password, blob[5:21]))
    if len(payload) < 4:
        raise ValueError("Berkas .xpdf terpotong.")
    size = struct.unpack(">I", payload[:4])[0]
    if not 1 <= size <= MAX_METADATA or 4 + size >= len(payload):
        raise ValueError("Panjang metadata .xpdf tidak valid.")
    try:
        metadata = json.loads(payload[4:4 + size].decode("utf-8"),
                              object_pairs_hook=_unique_object)
    except (UnicodeError, ValueError, RecursionError) as error:
        raise ValueError("Metadata .xpdf tidak valid.") from error
    validate_metadata(metadata)
    data = payload[4 + size:]
    validate_pdf(data)
    return metadata, data


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplikasi metadata.")
        result[key] = value
    return result


def read_shared(path, password):
    with open(path, "rb") as source:
        blob = source.read(MAX_FILE_SIZE + 1)
    return unpack_pdf(blob, password)
