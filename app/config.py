from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    base_url: str
    xero_client_id: str
    xero_client_secret: str
    xero_redirect_uri: str
    max_file_size_mb: int
    nebius_api_key: str
    base_coa_path: str
    db_user: str
    db_password: str
    db_name: str
    db_host: str
    db_port: int
    secret_key: str
    algorithm: str
    access_token_expire_minutes: int
    minio_root_user: str
    minio_root_password: str
    minio_bucket_name: str
    minio_endpoint: str
    celery_broker_url: str
    celery_result_backend: str
    flower_user: str
    flower_password: str
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password: str

    @property
    def database_url(self):
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}@"
            f"{self.db_host}:{self.db_port}/{self.db_name}"
        )
        # return f"postgresql+asyncpg://{self.db_user}:{self.db_password}@" f"localhost:5435/{self.db_name}"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    @staticmethod
    def get_prompt(name: str) -> str:
        return (Path("resources") / f"{name}.txt").read_text()


settings = Settings()
