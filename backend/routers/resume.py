from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Form, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
import uuid, json, re
from typing import List, Optional

from backend.db.session import get_db
from backend.db import crud
from backend.aws.s3 import upload_fileobj, get_object_bytes, put_json
from backend.services.pdf_extract import extract_text_from_pdf_bytes
from backend.core.deps import get_current_user
from backend.services.openai_analyze import analyze, generate_questions, evaluate_answer

router = APIRouter(prefix="/resumes", tags=["resumes"])

class ChatAnswerRequest(BaseModel):
    question: str
    answer: str
    history: Optional[List[dict]] = []

def _content_len(s: str) -> int:
    return len(re.sub(r"[\s\W_]+", "", s))

def split_resume_coverletter(full_text: str) -> tuple[str, str]:
    marker = "자기소개서"
    idx = full_text.find(marker)
    if idx == -1: return full_text, ""
    return full_text[:idx], full_text[idx:]

def decide_has_sections(resume_text: str, cover_text: str, min_chars: int = 50) -> tuple[bool, bool]:
    return _content_len(resume_text) >= min_chars, _content_len(cover_text) >= min_chars

@router.post("/upload")
def upload(
    file: UploadFile = File(...),
    target_job: str = Form(...), 
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """이력서 업로드 및 직무 저장"""
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="PDF만 가능합니다.")

    s3_key = f"resumes/{current_user.user_id}/{uuid.uuid4()}/{file.filename}"
    upload_fileobj(file.file, s3_key, content_type="application/pdf")

    # DB에 target_job 저장
    resume = crud.create_resume(db, current_user.user_id, file.filename, s3_key, target_job)
    return {"resume_id": resume.resume_id, "target_job": target_job}

@router.post("/{resume_id}/analyze")
def analyze_resume(resume_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """NCS 기준 기반 이력서 정밀 분석"""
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

@router.get("/{resume_id}/interview/questions")
def get_interview_questions(
    resume_id: int, 
    # 쿼리 파라미터를 통해 질문 개수와 유형을 받습니다.
    count: int = Query(5, description="생성할 질문 개수"),
    question_types: List[str] = Query(["기술", "인성", "프로젝트", "CS"], description="질문 유형 선택"),
    db: Session = Depends(get_db), 
    current_user=Depends(get_current_user)
):
    """ 강화된 질문 생성 로직 호출"""
    resume = crud.get_resume(db, resume_id)
    analysis = crud.get_resume_analysis(db, resume_id)
    
    if not analysis or not resume or resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="권한 없음 또는 분석 결과 없음")
    
    job_title = resume.target_job
    
    #  4개의 인자를 모두 전달합니다.
    questions = generate_questions(
        analysis_result=analysis.result_json, 
        job_title=job_title, 
        question_types=question_types, 
        count=count
    )
    return {"resume_id": resume_id, "job_title": job_title, "questions": questions}

@router.post("/{resume_id}/interview/evaluate")
def post_interview_evaluate(resume_id: int, data: ChatAnswerRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """실시간 꼬리 질문 인터뷰 수행"""
    resume = crud.get_resume(db, resume_id)
    if not resume or resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="권한 없음")
    
    job_title = resume.target_job
    result = evaluate_answer(data.question, data.answer, job_title, data.history)
    return {
        "resume_id": resume_id, "job_title": job_title,
        "evaluation": result.get("evaluation"), "score": result.get("score"),
        "next_question": result.get("next_question"),
        "history": data.history + [{"q": data.question, "a": data.answer}]
    }