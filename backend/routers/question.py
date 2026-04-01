from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional

from backend.db.session import get_db
from backend.db import crud
from backend.core.deps import get_current_user
# 🔴 [수정] openai_analyze -> question_service 로 변경 ✅
from backend.services.question_service import generate_questions, evaluate_answer

# 기존 구조와 똑같이 매핑되도록 prefix 설정
router = APIRouter(prefix="/resumes/{resume_id}/interview", tags=["interview"])

class ChatAnswerRequest(BaseModel):
    question: str
    answer: str
    history: Optional[List[dict]] = []

@router.get("/questions")
def get_interview_questions(
    resume_id: int, 
    count: int = Query(5, description="생성할 질문 개수"),
    question_types: List[str] = Query(["기술", "인성", "프로젝트", "CS"], description="질문 유형 선택"),
    db: Session = Depends(get_db), 
    current_user=Depends(get_current_user)
):
    """강화된 질문 생성 로직 호출"""
    resume = crud.get_resume(db, resume_id)
    analysis = crud.get_resume_analysis(db, resume_id)
    
    if not analysis or not resume or resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="권한 없음 또는 분석 결과 없음")
    
    job_title = resume.target_job
    
    # DB 구조에 따라 analysis.result 또는 analysis.result_json 중 맞는 것을 사용하세요.
    result_data = getattr(analysis, 'result_json', getattr(analysis, 'result', {}))

    questions = generate_questions(
        analysis_result=result_data, 
        job_title=job_title, 
        question_types=question_types, 
        count=count
    )
    return {"resume_id": resume_id, "job_title": job_title, "questions": questions}

@router.post("/evaluate")
def post_interview_evaluate(
    resume_id: int, 
    data: ChatAnswerRequest, 
    db: Session = Depends(get_db), 
    current_user=Depends(get_current_user)
):
    """실시간 꼬리 질문 인터뷰 수행 및 정밀 평가"""
    resume = crud.get_resume(db, resume_id)
    if not resume or resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="권한 없음")
    
    job_title = resume.target_job
    
    # Postman의 history 구조를 AI가 이해할 수 있는 구조로 변환
    formatted_history = []
    for item in data.history:
        if "q" in item and "a" in item:
            formatted_history.append({"role": "면접관", "content": item["q"]})
            formatted_history.append({"role": "지원자", "content": item["a"]})

    # AI 평가 함수 호출
    result = evaluate_answer(data.question, data.answer, job_title, formatted_history)
    
    return {
        "resume_id": resume_id, 
        "job_title": job_title,
        "evaluation_score": result.get("evaluation_score"),
        "logical_feedback": result.get("logical_feedback"),
        "technical_feedback": result.get("technical_feedback"),
        "attitude_feedback": result.get("attitude_feedback"),
        "next_tail_question": result.get("next_tail_question"),
        "history": data.history + [{"q": data.question, "a": data.answer}]
    }