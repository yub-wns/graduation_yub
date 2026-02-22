#여기에 테이블 추가하면됨
#ERD와 연결하는 부분

from sqlalchemy import Column, Integer, String,ForeignKey, DateTime
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import JSONB
from backend.db.base import Base

# 사용자 정보 테이블 
class User(Base):
    __tablename__ = "users"

    # user_id PK
    user_id = Column(String(15), primary_key=True, index=True)
    # email 필수 unique 지정
    email = Column(String(255), unique=True, nullable=False, index=True)
    # 원문 password 저장 X
    hashed_password = Column(String(255), nullable=False)

    username = Column(String(50), nullable=True)
    major = Column(String(100), nullable=True)
    grade = Column(String(20), nullable=True)
    target_job = Column(String(100), nullable=True)
    experience_level = Column(String(50), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

#사용자의 이력서, 자기소개서
class Resume(Base):
    __tablename__ = "resumes"

    resume_id = Column(Integer, primary_key=True, index=True)  # SERIAL/IDENTITY
    user_id = Column(String(15), ForeignKey("users.user_id"), nullable=False, index=True)

    original_filename = Column(String(255), nullable=False)
    pdf_s3_key = Column(String(1024), nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

#이력서, 자소서 분석 결과
class ResumeAnalysis(Base):
    __tablename__ = "resume_analyses"

    analysis_id = Column(Integer, primary_key=True, index=True)
    resume_id = Column(Integer, ForeignKey("resumes.resume_id"), nullable=False, index=True)
    result_json = Column(JSONB, nullable=False)
    result_s3_key = Column(String(1024), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)