from app.adapters.s3_client import create_s3_client
from app.adapters.s3_storage import S3Storage
from app.core.config import settings


def main() -> None:
    storage = S3Storage(create_s3_client(), settings.s3_bucket)
    storage.ensure_bucket()
    print(f"Bucket '{settings.s3_bucket}' is ready")


if __name__ == "__main__":
    main()
