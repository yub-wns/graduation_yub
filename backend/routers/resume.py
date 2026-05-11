from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Form
from sqlalchemy.orm import Session
import uuid, json, re
from pydantic import BaseModel

from backend.db.session import get_db
from backend.db import crud, models
from backend.aws.s3 import upload_fileobj, get_object_bytes, put_json
from backend.services.pdf_extract import extract_text_from_pdf_bytes
from backend.core.deps import get_current_user
# openai_analyze에서 evaluate_interview 함수를 가져옵니다.
from backend.services.openai_analyze import analyze, evaluate_interview 

router = APIRouter(prefix="/resumes", tags=["resumes"])

# --- [신규 추가: 요청 바디 모델] ---
class QuestionUpdate(BaseModel):
    is_saved: bool

# 면접 평가 요청 모델
class InterviewEvalRequest(BaseModel):
    question_id: int
    question: str
    answer: str
    question_type: str # 사용자가 선택한 유형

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


# --- [신규 추가: 면접 답변 평가 API - 별점 및 세분화 피드백 반영] ---
@router.post("/evaluate")
def evaluate_interview_api(
    eval_data: InterviewEvalRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # 1. DB에서 해당 질문과 연관된 직무 정보 가져오기 (하드코딩 방지)
    question = db.query(models.Question).filter(models.Question.question_id == eval_data.question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="질문을 찾을 수 없습니다.")
    
    # 질문 -> 세션 -> 직무 정보 추출
    job_title = question.session.target_job

    # 2. OpenAI 분석 호출 (세분화된 프롬프트 사용)
    result = evaluate_interview(
        question=eval_data.question,
        answer=eval_data.answer,
        question_type=eval_data.question_type,
        job_title=job_title
    )

    # 3. DB에 평가 결과 저장 (별점 및 피드백)
    db_eval = models.InterviewEvaluation(
        question_id=eval_data.question_id,
        star_rating=result["star_rating"],
        logical_feedback=result["logical_feedback"],
        technical_feedback=result["technical_feedback"],
        attitude_feedback=result["attitude_feedback"],
        next_tail_question=result["next_tail_question"]
    )
    db.add(db_eval)
    db.commit()
    db.refresh(db_eval)

    return result


# --- [기존 API 4종 유지] ---

@router.get("/sessions")
def get_sessions(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    sessions = db.query(models.QuestionSession).filter(
        models.QuestionSession.user_id == current_user.user_id
    ).all()
    return sessions

@router.get("/sessions/{session_id}/questions")
def get_session_questions(session_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    session = db.query(models.QuestionSession).filter(
        models.QuestionSession.session_id == session_id,
        models.QuestionSession.user_id == current_user.user_id
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="해당 세션을 찾을 수 없습니다.")
    return session.questions

@router.get("/questions/{question_id}")
def get_question_detail(question_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    question = db.query(models.Question).join(models.QuestionSession).filter(
        models.Question.question_id == question_id,
        models.QuestionSession.user_id == current_user.user_id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="질문을 찾을 수 없습니다.")
    return question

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