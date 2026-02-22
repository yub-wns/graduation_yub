from fastapi import APIRouter, Depends, File, UploadFile, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
import uuid, json
import re
from typing import List

from backend.db.session import get_db
from backend.db import crud
from backend.aws.s3 import upload_fileobj, get_object_bytes, put_json
from backend.services.pdf_extract import extract_text_from_pdf_bytes
from backend.core.deps import get_current_user

# 인터뷰 관련 함수들을 openai_analyze에서 불러옵니다.
from backend.services.openai_analyze import analyze, generate_questions, evaluate_answer

router = APIRouter(prefix="/resumes", tags=["resumes"])

# --- 데이터 모델 정의 ---
class AnswerRequest(BaseModel):
    question: str
    answer: str

# --- 합본 PDF 섹션 분리/판정 ---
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
    resume = crud.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    if resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="Not allowed")

    pdf_bytes = get_object_bytes(resume.pdf_s3_key)
    full_text = extract_text_from_pdf_bytes(pdf_bytes)

    resume_text, cover_text = split_resume_coverletter(full_text)
    has_resume, has_cover = decide_has_sections(resume_text, cover_text)

    if not has_resume and not has_cover:
        raise HTTPException(
            status_code=400,
            detail="PDF에서 분석할 텍스트를 추출하지 못했습니다.",
        )

    result = analyze(resume_text, cover_text, has_resume, has_cover)

    result_key = f"resume-analyses/{current_user.user_id}/{resume_id}/latest.json"
    put_json(result_key, json.dumps(result, ensure_ascii=False).encode("utf-8"))

    crud.upsert_resume_analysis(
        db,
        resume_id=resume_id,
        result_json=result,
        result_s3_key=result_key,
    )
    return {"resume_id": resume_id, "result_s3_key": result_key, "result": result}


# --- [수정 완료] 텍스트 기반 인터뷰 기능 (안전 패치 적용) ---

@router.get("/{resume_id}/interview/questions")
def get_interview_questions(
    resume_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """500 에러를 방지하기 위해 DB 검증 로직을 강화했습니다."""
    # 1. 이력서 소유권 검증 (Nested 관계인 analysis.resume 대신 crud 사용)
    resume = crud.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="이력서를 찾을 수 없습니다.")
    
    if resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="권한이 없습니다.")

    # 2. 분석 결과 데이터 가져오기
    analysis = crud.get_resume_analysis(db, resume_id)
    if not analysis or not analysis.result_json:
        raise HTTPException(status_code=404, detail="분석 결과가 없습니다. 먼저 분석(/analyze)을 완료해주세요.")

    # 3. 데이터 타입 안전장치 (JSON 문자열일 경우 변환)
    result_data = analysis.result_json
    if isinstance(result_data, str):
        try:
            result_data = json.loads(result_data)
        except:
            pass

    # 4. AI 질문 생성 호출 및 예외 처리
    try:
        questions = generate_questions(result_data)
        return {"resume_id": resume_id, "questions": questions}
    except Exception as e:
        print(f"❌ OpenAI 호출 에러: {e}")
        raise HTTPException(status_code=500, detail="AI가 면접 질문을 만드는 중 오류가 났습니다.")


@router.post("/{resume_id}/interview/evaluate")
def post_interview_evaluate(
    resume_id: int,
    data: AnswerRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """사용자가 입력한 답변을 분석하여 피드백과 점수를 제공합니다."""
    resume = crud.get_resume(db, resume_id)
    if not resume or resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="접근 권한이 없습니다.")

    try:
        evaluation = evaluate_answer(data.question, data.answer)
        return {
            "resume_id": resume_id,
            "question": data.question,
            "answer": data.answer,
            "evaluation": evaluation
        }
    except Exception as e:
        print(f"❌ AI 평가 에러: {e}")
        raise HTTPException(status_code=500, detail="AI가 답변을 평가하는 중 오류가 났습니다.")