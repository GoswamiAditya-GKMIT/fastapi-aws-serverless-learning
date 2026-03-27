import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Google OAuth
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str

    # JWT Authentication
    SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int

    # Database
    DATABASE_URL: str

    # AWS
    AWS_DEFAULT_REGION: str

    # S3
    S3_BUCKET_NAME: str

    # DynamoDB
    DYNAMODB_TABLE_NAME: str

    # CloudWatch
    CLOUDWATCH_LOG_GROUP: str
    CLOUDWATCH_LOG_STREAM: str

    # App
    APP_ENV: str

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
