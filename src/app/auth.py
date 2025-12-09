from datetime import datetime, timedelta
from typing import Optional, Dict

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.schemas import TokenData, User, UserInDB

# Секрет и алгоритм для JWT
SECRET_KEY = "very-secret-key-change-me"  # для ДЗ достаточно так, но в проде хранится в env
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Настройка хеширования паролей
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Настройка схемы OAuth2. tokenUrl - путь эндпоинта, который будет выдавать токен.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/token")


# Простая "база данных" пользователей в памяти (для ДЗ достаточно)
# Пароли здесь будут храниться в виде хеша.
fake_users_db: Dict[str, Dict] = {}


def create_test_users():
    """
    Заполняем фейковую БД пользователями.
    Пароли:
      - user / userpass
      - admin / adminpass
    """
    if fake_users_db:
        return  # уже инициализировано

    user_password_hash = get_password_hash("userpass")
    admin_password_hash = get_password_hash("adminpass")

    fake_users_db["user"] = {
        "username": "user",
        "full_name": "Regular User",
        "role": "user",
        "disabled": False,
        "hashed_password": user_password_hash,
    }

    fake_users_db["admin"] = {
        "username": "admin",
        "full_name": "Admin User",
        "role": "admin",
        "disabled": False,
        "hashed_password": admin_password_hash,
    }


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def get_user(username: str) -> Optional[UserInDB]:
    user_dict = fake_users_db.get(username)
    if user_dict is None:
        return None
    return UserInDB(**user_dict)


def authenticate_user(username: str, password: str) -> Optional[UserInDB]:
    user = get_user(username)
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    """
    Достаём пользователя из токена.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Не удалось проверить учетные данные",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username)
    except JWTError:
        raise credentials_exception

    user = get_user(token_data.username)
    if user is None:
        raise credentials_exception

    if user.disabled:
        raise HTTPException(status_code=400, detail="Пользователь отключен")

    return user


# Простейшая схема приоритета ролей
ROLE_PRIORITY = {
    "user": 1,
    "admin": 2,
}


def require_role(required_role: str):
    """
    Фабрика зависимостей для проверки роли.
    Пример использования в роуте:
      current_user: User = Depends(require_role("user"))
    """

    async def role_checker(current_user: User = Depends(get_current_user)) -> User:
        user_role = current_user.role
        if ROLE_PRIORITY.get(user_role, 0) < ROLE_PRIORITY.get(required_role, 0):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Недостаточно прав доступа",
            )
        return current_user

    return role_checker
