from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
import json

from backend.db.session import get_db
from backend.db import crud, models
from backend.core.deps import get_current_user
from backend.services.question_service import generate_questions, evaluate_answer

# 기존 구조 유지
router = APIRouter(prefix="/resumes/{resume_id}/interview", tags=["interview"])

# --- [Pydantic 모델] ---
class ChatAnswerRequest(BaseModel):
    question_id: int  # DB에 저장된 질문 ID를 받습니다.
    answer: str
    history: Optional[List[dict]] = []

class SessionCreateRequest(BaseModel):
    count: int = 5
    question_types: List[str] = ["기술", "인성", "프로젝트", "CS"]

class QuestionSaveRequest(BaseModel):
    is_saved: bool

# --- [라우터 로직] ---

# 1. 면접 세션 생성 및 질문 저장 (POST)
@router.post("/sessions")
def create_interview_session(
    resume_id: int, 
    data: SessionCreateRequest,
    db: Session = Depends(get_db), 
    current_user=Depends(get_current_user)
):
    """질문을 생성하고 DB 세션에 저장하는 핵심 로직"""
    resume = crud.get_resume(db, resume_id)
    analysis = crud.get_resume_analysis(db, resume_id)
    
    if not analysis or not resume or resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="권한 없음 또는 분석 결과 없음")
    
    # AI 질문 생성 호출
    result_data = getattr(analysis, 'result_json', getattr(analysis, 'result', {}))
    generated_raw_questions = generate_questions(
        analysis_result=result_data, 
        job_title=resume.target_job, 
        question_types=data.question_types, 
        count=data.count
    )

    # QuestionSession(부모) 생성
    new_session = models.QuestionSession(
        user_id=current_user.user_id,
        analysis_id=analysis.analysis_id,
        target_job=resume.target_job,
        question_types=data.question_types
    )
    db.add(new_session)
    db.flush() 

    # 개별 Question(자식)들 저장
    saved_questions = []
    for q_text in generated_raw_questions:
        new_q = models.Question(
            session_id=new_session.session_id,
            content=q_text,
            type="혼합" if len(data.question_types) > 1 else data.question_types[0],
            is_saved=False
        )
        db.add(new_q)
        saved_questions.append(new_q)
    
    db.commit()

    return {
        "session_id": new_session.session_id,
        "resume_id": resume_id,
        "job_title": resume.target_job,
        "questions": [
            {"question_id": q.question_id, "content": q.content, "type": q.type, "is_saved": q.is_saved} 
            for q in saved_questions
        ]
    }

# 2. 특정 세션의 모든 질문 조회 (GET) - 신규 추가
@router.get("/sessions/{session_id}/questions")
def get_session_questions(
    resume_id: int,
    session_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """팀장님 요청: 특정 세션에 저장된 질문 리스트를 다시 불러옵니다."""
    session = db.query(models.QuestionSession).filter(
        models.QuestionSession.session_id == session_id,
        models.QuestionSession.user_id == current_user.user_id
    ).first()

    if not session:
        raise HTTPException(status_code=404, detail="해당 세션을 찾을 수 없습니다.")
    
    return {
        "session_id": session.session_id,
        "target_job": session.target_job,
        "questions": session.questions
    }

# 3. 질문 보관/해제 기능 (PATCH) - 신규 추가
@router.patch("/questions/{question_id}/save")
def toggle_save_question(
    resume_id: int,
    question_id: int,
    data: QuestionSaveRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """팀장님 요청: 마음에 드는 질문을 보관(is_saved=True)하거나 해제합니다."""
    question = db.query(models.Question).filter(models.Question.question_id == question_id).first()
    
    if not question:
        raise HTTPException(status_code=404, detail="질문을 찾을 수 없습니다.")
    
    # 세션 소유주 확인
    if question.session.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="권한 없음")

    question.is_saved = data.is_saved
    db.commit()
    
    return {"question_id": question_id, "is_saved": question.is_saved, "message": "변경 완료 🙂"}

# 4. 실시간 답변 평가 (POST) - ID 기반으로 수정
@router.post("/evaluate")
def post_interview_evaluate(
    resume_id: int, 
    data: ChatAnswerRequest, 
    db: Session = Depends(get_db), 
    current_user=Depends(get_current_user)
):
    """저장된 질문 ID를 참조하여 정밀 평가를 수행합니다."""
    resume = crud.get_resume(db, resume_id)
    if not resume or resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="권한 없음")

    # DB에서 질문 내용 가져오기
    question_record = db.query(models.Question).filter(models.Question.question_id == data.question_id).first()
    if not question_record:
        raise HTTPException(status_code=404, detail="존재하지 않는 질문 ID입니다.")
    
    job_title = resume.target_job
    
    # 이전 대화 문맥 정리
    formatted_history = []
    for item in data.history:
        if "q" in item and "a" in item:
            formatted_history.append({"role": "면접관", "content": item["q"]})
            formatted_history.append({"role": "지원자", "content": item["a"]})

    # AI 평가 함수 호출 (DB에 저장된 질문 텍스트 사용)
    result = evaluate_answer(question_record.content, data.answer, job_title, formatted_history)
    
    return {
        "resume_id": resume_id, 
        "job_title": job_title,
        "question_id": data.question_id,
        "evaluation_score": result.get("evaluation_score"),
        "logical_feedback": result.get("logical_feedback"),
        "technical_feedback": result.get("technical_feedback"),
        "attitude_feedback": result.get("attitude_feedback"),
        "next_tail_question": result.get("next_tail_question"),
        "history": data.history + [{"q": question_record.content, "a": data.answer}]
    }