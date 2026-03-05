from fastapi import APIRouter, Depends, File, UploadFile, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
import uuid, json, re
from typing import List, Optional

from backend.db.session import get_db
from backend.db import crud
from backend.aws.s3 import upload_fileobj, get_object_bytes, put_json
from backend.services.pdf_extract import extract_text_from_pdf_bytes
from backend.core.deps import get_current_user

# 꼬리 질문 로직을 포함한 함수들을 불러옵니다.
from backend.services.openai_analyze import analyze, generate_questions, evaluate_and_followup

router = APIRouter(prefix="/resumes", tags=["resumes"])

# --- 데이터 모델 정의 ---
class ChatAnswerRequest(BaseModel):
    question: str
    answer: str
    history: Optional[List[dict]] = []

# --- 유틸리티 함수 ---
def _content_len(s: str) -> int:
    return len(re.sub(r"[\s\W_]+", "", s))

def split_resume_coverletter(full_text: str) -> tuple[str, str]:
    marker = "자기소개서"
    idx = full_text.find(marker)
    if idx == -1:
        return full_text, ""
    return full_text[:idx], full_text[idx:]

def decide_has_sections(resume_text: str, cover_text: str, min_chars: int = 50) -> tuple[bool, bool]:
    return _content_len(resume_text) >= min_chars, _content_len(cover_text) >= min_chars

# --- API 엔드포인트 ---

@router.post("/upload")
def upload(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="PDF만 업로드 가능합니다.")

    s3_key = f"resumes/{current_user.user_id}/{uuid.uuid4()}/{file.filename}"
    upload_fileobj(file.file, s3_key, content_type="application/pdf")

    resume = crud.create_resume(
        db,
        user_id=current_user.user_id,
        original_filename=file.filename,
        pdf_s3_key=s3_key,
    )
    return {"resume_id": resume.resume_id, "pdf_s3_key": resume.pdf_s3_key}

@router.post("/{resume_id}/analyze")
def analyze_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    # 1. 이력서 존재 및 권한 체크
    resume = crud.get_resume(db, resume_id)
    if not resume or resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="권한 없음 또는 이력서 없음")

    # 2. PDF 텍스트 추출 및 분석
    pdf_bytes = get_object_bytes(resume.pdf_s3_key)
    full_text = extract_text_from_pdf_bytes(pdf_bytes)
    resume_text, cover_text = split_resume_coverletter(full_text)
    has_resume, has_cover = decide_has_sections(resume_text, cover_text)

    if not has_resume and not has_cover:
        raise HTTPException(status_code=400, detail="분석할 텍스트가 부족합니다.")

    # 3. AI 분석 수행 및 DB 저장
    result = analyze(resume_text, cover_text, has_resume, has_cover)
    result_key = f"resume-analyses/{current_user.user_id}/{resume_id}/latest.json"
    put_json(result_key, json.dumps(result, ensure_ascii=False).encode("utf-8"))

    crud.upsert_resume_analysis(db, resume_id, result, result_key)
    return {"resume_id": resume_id, "result": result}

@router.get("/{resume_id}/interview/questions")
def get_interview_questions(
    resume_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """500 에러를 방지하기 위해 로직을 더 안전하게 분리했습니다."""
    # 1. 이력서 소유권 먼저 확인 (Relationship 에러 방지)
    resume = crud.get_resume(db, resume_id)
    if not resume or resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="이력서에 대한 권한이 없습니다.")

    # 2. 분석 결과 가져오기
    analysis = crud.get_resume_analysis(db, resume_id)
    if not analysis or not analysis.result_json:
        raise HTTPException(status_code=404, detail="분석 결과가 없습니다. 3단계를 먼저 완료해주세요.")

    # 3. 데이터 타입 체크 및 AI 질문 생성
    try:
        result_data = analysis.result_json
        if isinstance(result_data, str):
            result_data = json.loads(result_data)
        
        questions = generate_questions(result_data)
        return {"resume_id": resume_id, "questions": questions}
    except Exception as e:
        print(f"❌ 4단계 에러 발생: {e}") # 터미널에 에러 출력
        raise HTTPException(status_code=500, detail=f"질문 생성 중 오류: {str(e)}")

@router.post("/{resume_id}/interview/evaluate")
def post_interview_evaluate(
    resume_id: int,
    data: ChatAnswerRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    resume = crud.get_resume(db, resume_id)
    if not resume or resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="권한 없음")

    try:
        result = evaluate_and_followup(data.question, data.answer, data.history)
        return {
            "resume_id": resume_id,
            "evaluation": result.get("evaluation"),
            "score": result.get("score"),
            "next_question": result.get("next_question"),
            "history": data.history + [{"q": data.question, "a": data.answer}]
        }
    except Exception as e:
        print(f"❌ 5단계 에러 발생: {e}")
        raise HTTPException(status_code=500, detail="AI 평가 중 오류 발생")