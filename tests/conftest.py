import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://cinema:cinema@localhost:5432/cinema_db")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("S3_ACCESS_KEY", "minioadmin")
os.environ.setdefault("S3_SECRET_KEY", "minioadmin")
