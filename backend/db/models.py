from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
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
    # ⭐ 이 부분이 없어서 에러가 났던 것입니다.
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