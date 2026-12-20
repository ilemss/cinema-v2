from urllib.parse import quote

from botocore.client import BaseClient
from botocore.exceptions import BotoCoreError, ClientError

from app.adapters.file_storage import FileStorage, FileStorageError, StoredFileNotFound


class S3Storage(FileStorage):
    def __init__(
        self,
        client: BaseClient,
        bucket: str,
        public_client: BaseClient | None = None,
    ) -> None:
        self._client = client
        self._public_client = public_client or client
        self._bucket = bucket

    def ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError as e:
            code = str(e.response.get("Error", {}).get("Code", ""))
            if code in ("404", "NoSuchBucket", "NotFound"):
                try:
                    self._client.create_bucket(Bucket=self._bucket)
                except (ClientError, BotoCoreError) as create_err:
                    raise FileStorageError(f"Не удалось создать бакет {self._bucket}") from create_err
            else:
                raise FileStorageError(f"Ошибка проверки бакета {self._bucket}") from e
        except BotoCoreError as e:
            raise FileStorageError("Хранилище недоступно") from e

    def upload(
        self,
        key: str,
        data: bytes,
        content_type: str,
        metadata: dict[str, str] | None = None,
    ) -> str:
        params = {
            "Bucket": self._bucket,
            "Key": key,
            "Body": data,
            "ContentType": content_type,
        }
        if metadata:
            params["Metadata"] = {k.lower(): quote(str(v)) for k, v in metadata.items()}
        try:
            self._client.put_object(**params)
        except (ClientError, BotoCoreError) as e:
            raise FileStorageError(f"Не удалось сохранить {key}") from e
        return key

    def get_download_url(self, key: str, expires_in: int = 3600) -> str:
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
        except ClientError as e:
            code = str(e.response.get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NotFound"}:
                raise StoredFileNotFound(key) from e
            raise FileStorageError(f"Ошибка доступа к {key}") from e
        except BotoCoreError as e:
            raise FileStorageError("Хранилище недоступно") from e
        try:
            return self._public_client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=expires_in,
            )
        except (ClientError, BotoCoreError) as e:
            raise FileStorageError(f"Не удалось сформировать ссылку для {key}") from e

    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except (ClientError, BotoCoreError) as e:
            raise FileStorageError(f"Не удалось удалить {key}") from e
