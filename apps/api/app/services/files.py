"""Fișierele (pe disc sau într-un server S3), prin helperul comun din contract, cu criptare post-cuantică."""

import logging

from multivers_contracts.storage import get_bytes, make_client, put_bytes

log = logging.getLogger("multivers.files")


class Files:
    def __init__(self, client, bucket: str):
        self.client, self.bucket = client, bucket

    def ensure_bucket(self) -> None:
        try:
            if not self.client.bucket_exists(self.bucket):
                self.client.make_bucket(self.bucket)
        except Exception as exc:  # serverul S3 pornit mai târziu: API-ul merge mai departe
            log.warning("Stocarea nu răspunde (%s). Încărcările vor eșua până pornește.", exc)

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        put_bytes(self.client, self.bucket, key, data, content_type)

    def get(self, key: str) -> bytes:
        return get_bytes(self.client, self.bucket, key)

    def exists(self, key: str) -> bool:
        try:
            self.client.stat_object(self.bucket, key)
            return True
        except Exception:
            return False


class MemoryFiles:
    """Pentru teste."""

    def __init__(self):
        self.objects: dict[str, tuple[bytes, str]] = {}

    def ensure_bucket(self) -> None:
        pass

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        self.objects[key] = (data, content_type)

    def get(self, key: str) -> bytes:
        if key not in self.objects:
            raise KeyError(key)
        return self.objects[key][0]

    def exists(self, key: str) -> bool:
        return key in self.objects


def make_files(settings) -> Files:
    client = make_client(backend=settings.multivers_storage, directory=settings.multivers_storage_dir,
                         endpoint=settings.minio_endpoint, access_key=settings.minio_access_key,
                         secret_key=settings.minio_secret_key, secure=settings.minio_secure)
    log.info("Stocare: %s", getattr(client, "root", settings.minio_endpoint))
    return Files(client, settings.minio_bucket)
