from fastapi import APIRouter, Depends, HTTPException, status, File, UploadFile
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from backend.schemas.auth import SignupRequest
from backend.db.session import get_db
from backend.db import crud
from backend.core.security import create_access_token
from backend.core.security import decode_token
from backend.schemas.auth import TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])

#회원가입
@router.post("/signup")
def signup(payload:SignupRequest, db:Session=Depends(get_db)):
    if not (1 <= len(payload.user_id) <= 15):
        raise HTTPException(status_code=400, detail="user_id는 1~15자여야 합니다.")
    if crud.get_user_by_user_id(db, payload.user_id):
        raise HTTPException(status_code=400, detail="이미 존재하는 user_id입니다.")
    if crud.get_user_by_email(db, payload.email):
        raise HTTPException(status_code=400, detail="이미 사용 중인 email입니다.")
    if len(payload.password.encode("utf-8")) > 72:
        raise HTTPException(status_code=400, detail="비밀번호는 72바이트를 초과할 수 없습니다.")
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="비밀번호는 8자 이상이어야 합니다.")

    user = crud.create_user(
        db,
        user_id=payload.user_id,
        email=payload.email,
        password=payload.password,
        username=payload.username,
        major=payload.major,
        grade=payload.grade,
        target_job=payload.target_job,
        experience_level=payload.experience_level,
    )
    return {"user_id": user.user_id, "email": user.email}

#로그인 토큰 발행
@router.post("/token")
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    # OAuth2PasswordRequestForm의 username 필드에 user_id를 넣어서 씀
    user = crud.authenticate_user(db, user_id=form_data.username, password=form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect user_id or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(sub=user.user_id)
    return TokenResponse(access_token=token)

#로그인 토큰 확인
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

@router.get("/me")
def me(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    user_id = decode_token(token)
    user = crud.get_user_by_user_id(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

