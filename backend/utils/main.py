import os
import sys
from pathlib import Path

# 파이썬 경로 설정
BASE_DIR = Path(__file__).resolve().parent.parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware
from sqlalchemy import text

# .env 로드
env_path = BASE_DIR / ".env"
if env_path.exists():
    load_dotenv(str(env_path))

# 모듈 로드
from backend.db.session import engine
from backend.db.base import Base
# 🔴 [수정] 명칭 변경 반영 ✅
from backend.routers import question, resume, auth

app = FastAPI(title="AI Recruitment Coaching Platform")

# 업로드 용량 제한 미들웨어
MAX_UPLOAD_BYTES = 20 * 1024 * 1024 
class LimitUploadSize(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH"):
            cl = request.headers.get("content-length")
            if cl is not None and int(cl) > MAX_UPLOAD_BYTES:
                return Response(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        return await call_next(request)

app.add_middleware(LimitUploadSize)

# 라우터 등록
app.include_router(resume.router, prefix="/resume", tags=["Resume"])
# 🔴 [수정] question 라우터 연결 ✅
app.include_router(question.router, prefix="/resume", tags=["Interview"])
app.include_router(auth.router, prefix="/auth", tags=["Auth"])

@app.get("/")
def root():
    return {"message": "AI 취업 코치 API 서버가 정상 작동 중입니다!"}

if __name__ == "__main__":
    import uvicorn
    # uvicorn 실행 경로 확인 필요 (보통 backend.utils.main:app)
    uvicorn.run("backend.utils.main:app", host="127.0.0.1", port=8000, reload=True)