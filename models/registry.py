import io
import logging

import boto3
import joblib
from botocore.exceptions import ClientError

from config.settings import settings

logger = logging.getLogger(__name__)


class ModelRegistry:
    def __init__(
        self,
        bucket: str | None = None,
        prefix: str | None = None,
        region: str | None = None,
    ):
        self.bucket = bucket or settings.s3_bucket
        self.prefix = prefix or settings.s3_prefix
        self.s3 = boto3.client("s3", region_name=region or settings.aws_region)

    def _s3_key(self, version: str) -> str:
        return f"{self.prefix}/{version}/model.joblib"

    def upload(self, model, scaler, version: str) -> str:
        """Serialize model + scaler and upload to S3. Returns the S3 key."""
        buf = io.BytesIO()
        joblib.dump({"model": model, "scaler": scaler}, buf)
        buf.seek(0)

        s3_key = self._s3_key(version)
        self.s3.put_object(Bucket=self.bucket, Key=s3_key, Body=buf.getvalue())
        logger.info("Uploaded model %s to s3://%s/%s", version, self.bucket, s3_key)
        return s3_key

    def download(self, version: str):
        """Download and deserialize model + scaler from S3."""
        s3_key = self._s3_key(version)
        try:
            response = self.s3.get_object(Bucket=self.bucket, Key=s3_key)
            buf = io.BytesIO(response["Body"].read())
            data = joblib.load(buf)
            return data["model"], data["scaler"]
        except ClientError as e:
            logger.error("Failed to download model %s: %s", version, e)
            raise

    def list_versions(self) -> list[str]:
        """List all model versions stored in S3."""
        versions = []
        try:
            paginator = self.s3.get_paginator("list_objects_v2")
            for page in paginator.paginate(
                Bucket=self.bucket, Prefix=self.prefix + "/", Delimiter="/"
            ):
                for prefix_obj in page.get("CommonPrefixes", []):
                    # Extract version from prefix like "models/isolation_forest/v1.0.0/"
                    version = prefix_obj["Prefix"].rstrip("/").split("/")[-1]
                    versions.append(version)
        except ClientError as e:
            logger.error("Failed to list model versions: %s", e)
        return versions
