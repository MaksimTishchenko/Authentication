import torch
from pathlib import Path
from transformers import UperNetForSemanticSegmentation


def load_model(model_path: str = "models/upernet-convnext-tiny.pth"):
    """
    Загружает предобученную модель UperNet.
    Если локальный файл с весами существует – подгружаем его.
    Если нет – используем веса из Hugging Face по умолчанию.
    """
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    # Создаем модель с предобученными весами (архитектура + базовые веса)
    model = UperNetForSemanticSegmentation.from_pretrained(
        "openmmlab/upernet-convnext-tiny",
        num_labels=150,  # стандарт для ADE20K
        ignore_mismatched_sizes=True,
    )

    model_path = Path(model_path)
    if model_path.exists():
        # Загружаем сохранённые веса, если они есть
        state_dict = torch.load(model_path, map_location=device)
        model.load_state_dict(state_dict)
    else:
        print(
            f"[WARN] Файл с весами {model_path} не найден. "
            f"Использую веса из Hugging Face по умолчанию."
        )

    model.to(device)
    model.eval()

    return model
