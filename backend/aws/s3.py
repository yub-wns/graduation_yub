import boto3
from typing import Optional
# 리안이가 만든 환경 설정 클래스를 불러옵니다.
from backend.core.config import settings 

# [수정] 환경 변수에서 가져온 인증 정보를 명시적으로 boto3 클라이언트에 주입합니다.
s3 = boto3.client(
    "s3",
    aws_access_key_id=settings.AWS_ACCESS_KEY,
    aws_secret_access_key=settings.AWS_SECRET_KEY,
    region_name=settings.AWS_REGION
)

# S3 버킷 이름도 설정 클래스에서 가져옵니다.
S3_BUCKET = settings.S3_BUCKET

def upload_fileobj(fileobj, key: str, content_type: Optional[str] = None):
    """파일 객체를 S3 버킷에 업로드합니다."""
    extra = {}
    if content_type:
        extra["ExtraArgs"] = {"ContentType": content_type}
    
    # 500 에러 방지를 위해 업로드 로직을 명확히 수행합니다.
    if extra:
        return s3.upload_fileobj(fileobj, S3_BUCKET, key, **extra)
    return s3.upload_fileobj(fileobj, S3_BUCKET, key)

def get_object_bytes(key: str) -> bytes:
    """S3에서 파일 내용을 바이트 형태로 읽어옵니다."""
    obj = s3.get_object(Bucket=S3_BUCKET, Key=key)
    return obj["Body"].read()

def put_json(key: str, json_bytes: bytes):
    """분석 결과(JSON)를 S3에 저장합니다."""
    # ContentType 지정으로 브라우저에서 바로 확인하기 편하게 설정합니다.
    return s3.put_object(
        Bucket=S3_BUCKET, 
        Key=key, 
        Body=json_bytes, 
        ContentType="application/json"
    )