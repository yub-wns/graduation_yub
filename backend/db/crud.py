from sqlalchemy.orm import Session
from backend.db.models import User, Resume, ResumeAnalysis
from backend.core.security import hash_password, verify_password
from typing import Optional

# --- [1] 사용자(User) 관련 로직 ---

def get_user_by_user_id(db: Session, user_id: str):
    """아이디로 사용자 조회"""
    return db.query(User).filter(User.user_id == user_id).first()

def get_user_by_email(db: Session, email: str):
    """[핵심 추가] 이메일로 사용자 조회 (회원가입 중복 체크용)"""
    return db.query(User).filter(User.email == email).first()

def create_user(db: Session, user_id: str, email: str, password: str, **extra):
    """새 사용자 생성"""
    user = User(
        user_id=user_id, 
        email=email, 
        hashed_password=hash_password(password), 
        **extra
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def authenticate_user(db: Session, user_id: str, password: str):
    """사용자 인증 (로그인용)"""
    user = get_user_by_user_id(db, user_id)
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user

# --- [2] 이력서(Resume) 관련 로직 ---

def create_resume(db: Session, user_id: str, original_filename: str, pdf_s3_key: str, target_job: str) -> Resume:
    """이력서 업로드 정보 저장 (target_job 포함)"""
    obj = Resume(
        user_id=user_id,
        original_filename=original_filename,
        pdf_s3_key=pdf_s3_key,
        target_job=target_job 
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

def get_resume(db: Session, resume_id: int) -> Optional[Resume]:
    """특정 이력서 조회"""
    return db.query(Resume).filter(Resume.resume_id == resume_id).first()

# --- [3] 분석 결과(ResumeAnalysis) 관련 로직 ---

def get_resume_analysis(db: Session, resume_id: int) -> Optional[ResumeAnalysis]:
    """분석 결과 조회"""
    return db.query(ResumeAnalysis).filter(ResumeAnalysis.resume_id == resume_id).first()

def upsert_resume_analysis(db: Session, resume_id: int, result_json: dict, result_s3_key: str) -> ResumeAnalysis:
    """분석 결과 저장 또는 업데이트"""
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