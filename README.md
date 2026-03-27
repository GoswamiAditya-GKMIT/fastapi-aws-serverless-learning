# Serverless FastAPI + AWS Integration

A production-ready serverless backend built with FastAPI, successfully bridged to run on AWS Lambda via API Gateway (`Mangum`). This project demonstrates a comprehensive integration with multiple AWS services and secure external authentication.

## 🚀 Architecture overview

This project implements the "Lambda Monolith" (Lambda-lith) architecture.
- **Framework**: FastAPI (Python 3.13)
- **Deployment Hub**: AWS API Gateway (`$default` routing) + AWS Lambda
- **Authentication**: 100% Google OAuth 2.0 (via `authlib`). Local authentication has been explicitly removed for security.

### Integrated AWS Services
1. **AWS Lambda**: Hosts the core application code.
2. **Amazon RDS (PostgreSQL)**: The primary relational database for Users and Posts. Accessed via `SQLAlchemy`.
3. **Amazon S3**: File storage for post images. Generates public URLs and stores exact object keys for cascaded deletion.
4. **Amazon DynamoDB**: NoSQL metadata store (Single-Table Design). Handles transient metadata like Post Tags, View Counts, and Audit Logs (`ACTIVITY#<ts>`).
5. **Amazon CloudWatch**: Unified structured logging (via `watchtower`) in production.

## 📦 Local Development

### 1. Requirements
*   Python 3.13
*   `uv` (fast Python package manager)
*   Local PostgreSQL database

### 2. Environment Setup
Copy the example `.env` file and fill in your credentials:
```bash
cp .env.example .env
```
*(You will need your Google Cloud Console Client ID/Secret, and a local PostgreSQL connection string).*

### 3. Installation & Run
```bash
uv venv
source .venv/bin/activate
uv pip install -r pyproject.toml

# Run database migrations
alembic upgrade head

# Start the local server
uv run uvicorn app.main:app --reload
```

## ☁️ Deployment to AWS Lambda

Unlike automated SAM setups, this project was designed specifically to master manual deployment mechanics on AWS via the console. 

Because Lambda running Python 3.13 on `x86_64` uses Amazon Linux 2023, you **must package Linux-compatible wheels** natively, even if you are developing on a Mac.

### Deployment Packaging Steps

1. **Clear and prepare a build folder**:
   ```bash
   rm -rf build && mkdir build
   cp -r app build/
   ```

2. **Download Linux binaries using `uv pip`**:
   ```bash
   uv pip install -r pyproject.toml --target build/ --python-platform x86_64-manylinux2014 --python-version 3.13 --only-binary :all:
   ```

3. **Zip and Deploy**:
   ```bash
   cd build
   zip -r ../deployment.zip .
   cd ..
   ```
   *Upload the `deployment.zip` to your AWS Lambda Console.*

## 🔐 Environment Notes for Lambda
Do not upload your `.env` file to Lambda! Instead, securely configure them in the Lambda Console under **Configuration -> Environment variables**. 

**Important Security Note on AWS Credentials**:
Do not explicitly supply `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` to Lambda. Ensure they are entirely deleted from both the `.env` upload and the Lambda settings. Boto3 is configured to organically inherit credentials from the IAM Execution Role assigned to the Lambda Function, leveraging automatic session token rotation.
