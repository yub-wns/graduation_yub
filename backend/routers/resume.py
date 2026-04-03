from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Form
from sqlalchemy.orm import Session
import uuid, json, re
from pydantic import BaseModel # 추가

from backend.db.session import get_db
from backend.db import crud, models # models 추가
from backend.aws.s3 import upload_fileobj, get_object_bytes, put_json
from backend.services.pdf_extract import extract_text_from_pdf_bytes
from backend.core.deps import get_current_user
from backend.services.openai_analyze import analyze 

# 이력서 전용 라우터
router = APIRouter(prefix="/resumes", tags=["resumes"])

# --- [신규 추가: 요청 바디 모델] ---
class QuestionUpdate(BaseModel):
    is_saved: bool

# --- [기존 헬퍼 함수] ---
def _content_len(s: str) -> int:
    return len(re.sub(r"[\s\W_]+", "", s))

def split_resume_coverletter(full_text: str) -> tuple[str, str]:
    marker = "자기소개서"
    idx = full_text.find(marker)
    if idx == -1: return full_text, ""
    return full_text[:idx], full_text[idx:]

def decide_has_sections(resume_text: str, cover_text: str, min_chars: int = 50) -> tuple[bool, bool]:
    return _content_len(resume_text) >= min_chars, _content_len(cover_text) >= min_chars


# 1. 이력서 업로드
@router.post("/upload")
def upload(
    file: UploadFile = File(...),
    target_job: str = Form(...), 
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="PDF만 가능합니다.")

    s3_key = f"resumes/{current_user.user_id}/{uuid.uuid4()}/{file.filename}"
    upload_fileobj(file.file, s3_key, content_type="application/pdf")

    resume = crud.create_resume(db, current_user.user_id, file.filename, s3_key, target_job)
    return {"resume_id": resume.resume_id, "target_job": target_job}


# 2. 이력서 정밀 분석
@router.post("/{resume_id}/analyze")
def analyze_resume(resume_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    resume = crud.get_resume(db, resume_id)
    if not resume or resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="권한 없음")
    
    job_title = resume.target_job
    pdf_bytes = get_object_bytes(resume.pdf_s3_key)
    full_text = extract_text_from_pdf_bytes(pdf_bytes)
    resume_text, cover_text = split_resume_coverletter(full_text)
    has_resume, has_cover = decide_has_sections(resume_text, cover_text)

    result = analyze(resume_text, cover_text, has_resume, has_cover, job_title)
    
    result_key = f"resume-analyses/{current_user.user_id}/{resume_id}/latest.json"
    put_json(result_key, json.dumps(result, ensure_ascii=False).encode("utf-8"))
    
    crud.upsert_resume_analysis(db, resume_id, result, result_key)
    
    return {"resume_id": resume_id, "job_title": job_title, "result": result}


# --- [신규 추가: 팀장님 요청 API 4종] ---

# 3. GET /sessions : 로그인한 사용자의 모든 면접 세션 조회
@router.get("/sessions")
def get_sessions(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    sessions = db.query(models.QuestionSession).filter(
        models.QuestionSession.user_id == current_user.user_id
    ).all()
    return sessions

# 4. GET /sessions/{session_id}/questions : 특정 세션의 모든 질문 조회
@router.get("/sessions/{session_id}/questions")
def get_session_questions(session_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    # 세션 소유권 확인
    session = db.query(models.QuestionSession).filter(
        models.QuestionSession.session_id == session_id,
        models.QuestionSession.user_id == current_user.user_id
    ).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="해당 세션을 찾을 수 없습니다.")
    
    return session.questions

# 5. GET /questions/{question_id} : 특정 질문 상세 조회
@router.get("/questions/{question_id}")
def get_question_detail(question_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    # 사용자의 세션에 속한 질문인지 확인하며 조회
    question = db.query(models.Question).join(models.QuestionSession).filter(
        models.Question.question_id == question_id,
        models.QuestionSession.user_id == current_user.user_id
    ).first()
    
    if not question:
        raise HTTPException(status_code=404, detail="질문을 찾을 수 없습니다.")
    
    return question

# 6. PATCH /questions/{question_id} : 질문 보관 여부(is_saved) 수정
@router.patch("/questions/{question_id}")
def update_question_save_status(
    question_id: int, 
    update_data: QuestionUpdate, 
    db: Session = Depends(get_db), 
    current_user=Depends(get_current_user)
):
    question = db.query(models.Question).join(models.QuestionSession).filter(
        models.Question.question_id == question_id,
        models.QuestionSession.user_id == current_user.user_id
    ).first()
    
    if not question:
        raise HTTPException(status_code=404, detail="질문을 찾을 수 없습니다.")
    
    question.is_saved = update_data.is_saved
    db.commit()
    db.refresh(question)
    
    return question