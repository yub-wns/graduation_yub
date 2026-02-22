#현재 유저 의존성
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import JWTError

from backend.db.session import get_db
from backend.db.crud import get_user_by_user_id
from backend.core.security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

def get_current_user(db: Session = Depends(get_db), token: str = Depends(oauth2_scheme)):
    try:
        user_id = decode_token(token) #token의 sub에서 user_id 꺼내는 함수
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = get_user_by_user_id(db, user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user