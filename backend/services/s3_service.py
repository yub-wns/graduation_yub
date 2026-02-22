#안드로이드가 업로드한 pdf랑 음성파일을 S3에 저장함
import io
import json
import boto3
from backend.core.config import settings

s3 = boto3.client(
    "s3",
    aws_access_key_id=settings.AWS_ACCESS_KEY,
    aws_secret_access_key=settings.AWS_SECRET_KEY,
    region_name=settings.AWS_REGION
)

#이력서, 자소서 s3 업로드
def upload_bytes_to_s3(data: bytes, key: str, content_type: str) -> str:
    bio = io.BytesIO(data)
    s3.upload_fileobj(
        bio,
        settings.S3_BUCKET,
        key,
        ExtraArgs={"ContentType": content_type},
    )
    return key  # DB에는 key 저장 [web:109]

def upload_json_to_s3(obj: dict, key: str) -> str:
    data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    return upload_bytes_to_s3(data, key, content_type="application/json")