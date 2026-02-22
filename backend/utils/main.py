import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware

# 1단계: .env 경로 설정 (utils -> backend -> root)
BASE_DIR = Path(__file__).resolve().parent.parent.parent
env_path = BASE_DIR / ".env"

sys.path.append(str(BASE_DIR))

# 2단계: 환경 변수 로드 및 확인
if env_path.exists():
    load_dotenv(str(env_path))
    print(f"✅ 환경 설정 로드 성공: {env_path}")
else:
    print(f"❌ 설정 파일을 찾을 수 없습니다: {env_path}")

# 3단계: 모듈 로드 (HRD 관련 로직 제외)
from backend.routers import resume, auth

app = FastAPI(title="AI Recruitment Coaching Platform")

# 업로드 크기 20MB 제한 미들웨어
MAX_UPLOAD_BYTES = 20 * 1024 * 1024 

class LimitUploadSize(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH"):
            cl = request.headers.get("content-length")
            if cl is not None and int(cl) > MAX_UPLOAD_BYTES:
                return Response(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        return await call_next(request)

app.add_middleware(LimitUploadSize)

# 라우터 등록 (깔끔하게 정리)
app.include_router(resume.router, prefix="/resume", tags=["Resume"])
app.include_router(auth.router, prefix="/auth", tags=["Auth"])

@app.get("/")
def root():
    return {"message": "AI 취업 코치 API 서버가 HRD 제외 버전으로 동작 중입니다!"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)