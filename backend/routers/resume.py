from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Form
from sqlalchemy.orm import Session
import uuid, json, re

from backend.db.session import get_db
from backend.db import crud
from backend.aws.s3 import upload_fileobj, get_object_bytes, put_json
from backend.services.pdf_extract import extract_text_from_pdf_bytes
from backend.core.deps import get_current_user
from backend.services.openai_analyze import analyze 

# 이력서 전용 라우터 (업로드 및 분석 담당)
router = APIRouter(prefix="/resumes", tags=["resumes"])

# --- [헬퍼 함수] ---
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
    """이력서 업로드 및 직무 저장"""
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="PDF만 가능합니다.")

    s3_key = f"resumes/{current_user.user_id}/{uuid.uuid4()}/{file.filename}"
    upload_fileobj(file.file, s3_key, content_type="application/pdf")

    # DB에 target_job 저장
    resume = crud.create_resume(db, current_user.user_id, file.filename, s3_key, target_job)
    return {"resume_id": resume.resume_id, "target_job": target_job}


# 2. 이력서 정밀 분석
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

    # 분석 수행
    result = analyze(resume_text, cover_text, has_resume, has_cover, job_title)
    
    result_key = f"resume-analyses/{current_user.user_id}/{resume_id}/latest.json"
    put_json(result_key, json.dumps(result, ensure_ascii=False).encode("utf-8"))
    
    # DB 저장 (upsert)
    crud.upsert_resume_analysis(db, resume_id, result, result_key)
    
    return {"resume_id": resume_id, "job_title": job_title, "result": result}
