from pydantic import BaseModel
from typing import Optional, Literal


class HealthCheck(BaseModel):
    status: str = "OK"


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    username: Optional[str] = None


# Пользователь, который возвращается наружу (без пароля)
class User(BaseModel):
    username: str
    full_name: Optional[str] = None
    role: Literal["user", "admin"]
    disabled: Optional[bool] = False


# Внутреннее представление пользователя (с паролем)
class UserInDB(User):
    hashed_password: str
