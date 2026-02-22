from typing import Optional
from pydantic import BaseModel, Field

#회원가입 routers/auth.py랑 나눠서 씀
class SignupRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=15)
    email: str
    password: str = Field(min_length=8)
    username: Optional[str] = None
    major: Optional[str] = None
    grade: Optional[str] = None
    target_job: Optional[str] = None
    experience_level: Optional[str] = None

#토큰 응답
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"