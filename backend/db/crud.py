from sqlalchemy.orm import Session
from backend.db.models import User
from backend.db.models import Resume, ResumeAnalysis
from backend.core.security import hash_password, verify_password
from typing import Optional

# --- [1] 유저(User) 관련 기능 ---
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
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user

# --- [2] 이력서(Resume) 관련 기능 ---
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

# --- [3] 이력서 분석(ResumeAnalysis) 관련 기능 ---

# ⭐ 이 함수가 누락되어 AttributeError가 발생했습니다!
def get_resume_analysis(db: Session, resume_id: int) -> Optional[ResumeAnalysis]:
    """DB에서 특정 이력서의 분석 결과 데이터를 조회합니다."""
    return db.query(ResumeAnalysis).filter(ResumeAnalysis.resume_id == resume_id).first()

def create_resume_analysis(db: Session, resume_id: int, result_json: dict, result_s3_key: str) -> ResumeAnalysis:
    obj = ResumeAnalysis(
        resume_id=resume_id,
        result_json=result_json,
        result_s3_key=result_s3_key,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

def upsert_resume_analysis(db: Session, resume_id: int, result_json: dict, result_s3_key: str) -> ResumeAnalysis:
    """분석 결과가 이미 있으면 업데이트하고, 없으면 새로 생성합니다."""
    obj = db.query(ResumeAnalysis).filter(ResumeAnalysis.resume_id == resume_id).first()
    if obj:
        obj.result_json = result_json
        obj.result_s3_key = result_s3_key
        db.commit()
        db.refresh(obj)
        return obj
    
    obj = ResumeAnalysis(
        resume_id=resume_id, 
        result_json=result_json, 
        result_s3_key=result_s3_key
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj