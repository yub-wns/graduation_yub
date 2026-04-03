from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Boolean
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from backend.db.base import Base

class User(Base):
    __tablename__ = "users"
    user_id = Column(String(15), primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    username = Column(String(50), nullable=True)
    major = Column(String(100), nullable=True)
    grade = Column(String(20), nullable=True)
    target_job = Column(String(100), nullable=True)
    experience_level = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

class Resume(Base):
    __tablename__ = "resumes"
    resume_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(15), ForeignKey("users.user_id"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    pdf_s3_key = Column(String(1024), nullable=False)
    target_job = Column(String(100), nullable=False) 
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

class ResumeAnalysis(Base):
    __tablename__ = "resume_analyses"
    analysis_id = Column(Integer, primary_key=True, index=True)
    resume_id = Column(Integer, ForeignKey("resumes.resume_id"), nullable=False, index=True)
    result_json = Column(JSONB, nullable=False)
    result_s3_key = Column(String(1024), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    resume = relationship("Resume")

# --- [신규 추가: 질문 세션 모델] ---
class QuestionSession(Base):
    __tablename__ = "question_sessions"
    session_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(15), ForeignKey("users.user_id"), nullable=False)
    analysis_id = Column(Integer, ForeignKey("resume_analyses.analysis_id"), nullable=False)
    target_job = Column(String(100), nullable=False)
    question_types = Column(JSONB, nullable=False) # 선택한 유형들 저장
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 관계 설정
    questions = relationship("Question", back_populates="session", cascade="all, delete-orphan")

# --- [신규 추가: 개별 질문 모델] ---
class Question(Base):
    __tablename__ = "questions"
    question_id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("question_sessions.session_id"), nullable=False)
    content = Column(String, nullable=False) # 질문 내용
    type = Column(String(50), nullable=True)   # 질문 유형
    is_saved = Column(Boolean, default=False)  # 보관 여부
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    session = relationship("QuestionSession", back_populates="questions")