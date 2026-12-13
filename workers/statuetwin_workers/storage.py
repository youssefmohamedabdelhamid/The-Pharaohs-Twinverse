from __future__ import annotations

import hashlib

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from . import config


class Store:
    def __init__(self):
        self.s3 = boto3.client("s3", endpoint_url=config.S3_ENDPOINT, aws_access_key_id=config.S3_ACCESS_KEY,
                               aws_secret_access_key=config.S3_SECRET_KEY, region_name="us-east-1",
                               config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 3}))

    def get(self, key: str) -> bytes:
        return self.s3.get_object(Bucket=config.S3_BUCKET, Key=key)["Body"].read()

    def exists(self, key: str) -> bool:
        try:
            self.s3.head_object(Bucket=config.S3_BUCKET, Key=key)
            return True
        except ClientError:
            return False

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        """Idempotent output write: a retried attempt that finds identical bytes reuses them."""
        self.s3.put_object(Bucket=config.S3_BUCKET, Key=key, Body=data, ContentType=content_type)
        return hashlib.sha256(data).hexdigest()
