"""Document file storage (design §10: MinIO for the hackathon, S3 later).

Kept behind two functions so tests can swap in an in-memory store.
"""

import io
from functools import cache

from minio import Minio
from minio.error import S3Error

from app.core.config import get_settings


@cache
def _client() -> Minio:
    s = get_settings()
    client = Minio(
        s.minio_endpoint,
        access_key=s.minio_access_key,
        secret_key=s.minio_secret_key,
        secure=False,
    )
    if not client.bucket_exists(s.minio_bucket):
        client.make_bucket(s.minio_bucket)
    return client


def put(key: str, data: bytes, content_type: str) -> None:
    _client().put_object(
        get_settings().minio_bucket, key, io.BytesIO(data), len(data), content_type=content_type
    )


def get(key: str) -> bytes:
    response = _client().get_object(get_settings().minio_bucket, key)
    try:
        return response.read()
    finally:
        response.close()
        response.release_conn()


def find(key: str) -> bytes | None:
    """The object, or None when it was never stored (used by the TTS cache)."""
    try:
        return get(key)
    except S3Error:
        return None
