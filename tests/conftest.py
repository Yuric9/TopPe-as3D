import pytest

from app.config import settings


@pytest.fixture(autouse=True)
def isolar(tmp_path, monkeypatch):
    """Cada teste usa uma pasta de dados vazia e chaves falsas: nada vai para a internet."""
    monkeypatch.setattr(settings, "data_dir", tmp_path / "dados")
    monkeypatch.setattr(settings, "api_key", "segredo")
    monkeypatch.setattr(settings, "shopee_app_id", "123")
    monkeypatch.setattr(settings, "shopee_secret", "abc")
    monkeypatch.setattr(settings, "telegram_bot_token", "")
    monkeypatch.setattr(settings, "telegram_chat_id", "")
    monkeypatch.setattr(settings, "demo", False)
    return tmp_path
