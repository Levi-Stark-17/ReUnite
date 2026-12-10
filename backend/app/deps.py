from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import AppError
from app.models import Admin
from app.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/admin/login")


def get_current_admin(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Admin:
    admin = db.get(Admin, decode_access_token(token))
    if admin is None or not admin.is_active:
        raise AppError(401, "Invalid or expired token.", headers={"WWW-Authenticate": "Bearer"})
    return admin


CurrentAdmin = Annotated[Admin, Depends(get_current_admin)]
