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
from backend.routers import question, resume, auth

# ⭐ [DB 강제 리셋 로직] 신규 테이블(sessions, questions) 생성을 위해 추가되었습니다.
def init_db():
    print("⚠️ DB 테이블 강제 초기화 시작 (CASCADE)...")
    try:
        with engine.connect() as conn:
            # PostgreSQL 전용 명령: 신규 테이블들까지 포함하여 삭제합니다.
            conn.execute(text("DROP TABLE IF EXISTS questions, question_sessions, resume_analyses, resumes, users, analysis_results CASCADE"))
            conn.commit()
        
        # 새로운 모델 구조(QuestionSession, Question 포함)로 테이블을 다시 생성합니다.
        Base.metadata.create_all(bind=engine)
        print("✅ DB 리셋 및 세션/질문 테이블 생성 성공!")
    except Exception as e:
        print(f"❌ DB 초기화 실패: {e}")

# 🚀 서버 시작 시 딱 한 번 실행하여 테이블을 만듭니다. 
# 테이블 생성 후에는 다시 앞에 '#'을 붙여 주석 처리하세요!
#init_db() 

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
app.include_router(question.router, prefix="/resume", tags=["Interview"])
app.include_router(auth.router, prefix="/auth", tags=["Auth"])

@app.get("/")
def root():
    return {"message": "AI 취업 코치 API 서버가 정상 작동 중입니다!"}

if __name__ == "__main__":
    import uvicorn
    # uvicorn 실행 경로 확인 필요
    uvicorn.run("backend.utils.main:app", host="127.0.0.1", port=8000, reload=True)