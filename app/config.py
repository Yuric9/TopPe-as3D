import re
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Chave que protege a API (header X-API-Key). Vazia = sem proteção (só para testar no seu PC).
    api_key: str = ""
    cors_origins: str = "http://localhost:3000"

    # API de Afiliados da Shopee (https://affiliate.shopee.com.br -> Open API)
    shopee_app_id: str = ""
    shopee_secret: str = ""

    # Telegram: robô (BotFather) e canal/grupo onde chega o relatório
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # Onde ficam o histórico de vendas e o último ranking
    data_dir: Path = Path("dados")
    monitoramento: Path = Path("monitoramento.yml")
    # Quantos dias o robô guarda de histórico de cada peça
    guardar_dias: int = 120
    # DEMO=true usa dados de exemplo (inventados), para ver o painel funcionando sem as chaves
    demo: bool = False

    @property
    def shopee_configurada(self) -> bool:
        return bool(self.shopee_app_id and self.shopee_secret)

    @property
    def telegram_configurado(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    @property
    def telegram_destino(self) -> str:
        """Aceita '@canal', 'canal', 't.me/canal', 'https://t.me/canal' ou o id numérico (-100...)."""
        valor = self.telegram_chat_id.strip().strip('"').strip("'")
        valor = re.sub(r"^(https?://)?(www\.)?(t|telegram)\.(me|dog)/", "", valor).split("?")[0].strip("/")
        if valor and not valor.startswith(("@", "-", "+")) and not valor.lstrip("-").isdigit():
            valor = "@" + valor
        return valor

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
