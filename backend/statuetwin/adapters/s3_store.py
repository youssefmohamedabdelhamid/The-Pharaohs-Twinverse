"""S3 object-store adapter (IObjectStore). Works with any S3-compatible server
(SeaweedFS in the prototype deployment, MinIO in the Milestone 2 design)."""
from __future__ import annotations

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from ..config import settings


class WriteOnceViolation(Exception):
    pass


class S3ObjectStore:
    def __init__(self, endpoint: str | None = None, bucket: str | None = None):
        self.bucket = bucket or settings.s3_bucket
        self.client = boto3.client(
            "s3", endpoint_url=endpoint or settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key, aws_secret_access_key=settings.s3_secret_key,
            region_name="us-east-1", config=Config(signature_version="s3v4", s3={"addressing_style": "path"},
                                                   retries={"max_attempts": 5, "mode": "standard"}),
        )

    def ensure_bucket(self) -> None:
        try:
            self.client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self.client.create_bucket(Bucket=self.bucket)

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError:
            return False

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream", *,
            write_once: bool = False) -> None:
        # Write-once is enforced by the adapter: the prototype store has no S3 object lock.
        if write_once and self.exists(key):
            raise WriteOnceViolation(key)
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)

    def get(self, key: str) -> bytes:
        return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
