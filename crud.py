from sqlalchemy.orm import Session
from backend.db.models import User, Resume, ResumeAnalysis
from backend.core.security import hash_password, verify_password
from typing import Optional

# --- 유저 관련 ---
def get_user_by_user_id(db: Session, user_id: str):
    return db.query(User).filter(User.user_id == user_id).first()

def get_user_by_email(db: Session, email: str):
    return db.query(User).filter(User.email == email).first()

def create_user(db: Session, user_id: str, email: str, password: str, **extra):
    user = User(
        user_id=user_id,
        email=email,
        hashed_password=hash_password(password),
        **extra,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def authenticate_user(db: Session, user_id: str, password: str):
    user = get_user_by_user_id(db, user_id)
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user

# --- 이력서 관련 ---
def create_resume(db: Session, user_id: str, original_filename: str, pdf_s3_key: str) -> Resume:
    obj = Resume(
        user_id=user_id,
        original_filename=original_filename,
        pdf_s3_key=pdf_s3_key,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

def get_resume(db: Session, resume_id: int) -> Optional[Resume]:
    return db.query(Resume).filter(Resume.resume_id == resume_id).first()

# --- 분석 관련 (AttributeError 방지용 핵심 함수) ---
def get_resume_analysis(db: Session, resume_id: int) -> Optional[ResumeAnalysis]:
    """DB에서 분석 결과를 가져옵니다."""
    return db.query(ResumeAnalysis).filter(ResumeAnalysis.resume_id == resume_id).first()

def upsert_resume_analysis(db: Session, resume_id: int, result_json: dict, result_s3_key: str) -> ResumeAnalysis:
    """분석 결과가 있으면 업데이트, 없으면 생성합니다."""
    obj = db.query(ResumeAnalysis).filter(ResumeAnalysis.resume_id == resume_id).first()
    if obj:
        obj.result_json = result_json
        obj.result_s3_key = result_s3_key
        db.commit()
        db.refresh(obj)
        return obj
    
    obj = ResumeAnalysis(resume_id=resume_id, result_json=result_json, result_s3_key=result_s3_key)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj