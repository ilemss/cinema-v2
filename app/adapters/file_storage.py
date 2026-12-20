from abc import ABC, abstractmethod


class FileStorageError(Exception):
    pass


class StoredFileNotFound(FileStorageError):
    pass


class FileStorage(ABC):
    @abstractmethod
    def upload(
        self,
        key: str,
        data: bytes,
        content_type: str,
        metadata: dict[str, str] | None = None,
    ) -> str:
        pass

    @abstractmethod
    def get_download_url(self, key: str, expires_in: int = 3600) -> str:
        pass

    @abstractmethod
    def delete(self, key: str) -> None:
        pass

    @abstractmethod
    def ensure_bucket(self) -> None:
        pass
