from fastapi import FastAPI, File, UploadFile, HTTPException, Depends
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from PIL import Image
import io
import torch
from datetime import timedelta

from app.model_loader import load_model
from app.image_utils import preprocess_image, postprocess_mask, decode_ade20k_mask
from app.schemas import Token, User
from app.auth import (
    authenticate_user,
    create_access_token,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    create_test_users,
    require_role,
)

app = FastAPI(title="ML Model Serving - UperNet Segmentation with Auth")

# Инициализация фейковых пользователей для ДЗ
create_test_users()

# Загрузка модели при старте
try:
    model = load_model()
except Exception as e:
    raise RuntimeError(f"Не удалось загрузить модель: {e}")


@app.get("/health")
def health_check():
    return {"status": "OK"}


@app.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    """
    Эндпоинт для получения JWT токена.
    Использует стандартный OAuth2PasswordRequestForm:
      - username
      - password
    """
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=400,
            detail="Неверный логин или пароль",
        )

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "role": user.role},
        expires_delta=access_token_expires,
    )

    return {"access_token": access_token, "token_type": "bearer"}


@app.post("/segment")
async def segment_image(
    file: UploadFile = File(...),
    current_user: User = Depends(require_role("user")),  # RBAC: нужен как минимум user
):
    """
    Принимает изображение (multipart/form-data, параметр file),
    возвращает PNG с цветной маской сегментации.
    Доступ только для аутентифицированных пользователей с ролью >= user.
    """
    # Читаем и открываем изображение
    try:
        contents = await file.read()
        image = Image.open(io.BytesIO(contents)).convert("RGB")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Ошибка чтения изображения: {e}")

    # Предобработка
    pixel_values = preprocess_image(image)

    # Переносим вход на то же устройство, где находится модель (CPU/GPU)
    device = next(model.parameters()).device
    pixel_values = pixel_values.to(device)

    # Инференс
    with torch.no_grad():
        outputs = model(pixel_values=pixel_values)

    # Постобработка
    mask = postprocess_mask(outputs)
    result_image = decode_ade20k_mask(mask)

    # Подготавливаем к отправке
    byte_io = io.BytesIO()
    result_image.save(byte_io, format="PNG")
    byte_io.seek(0)

    return StreamingResponse(byte_io, media_type="image/png")
