"""Data e hora sempre no horário de Brasília (o servidor do GitHub e da Vercel usa UTC)."""
from datetime import date, datetime, timedelta, timezone

BRASILIA = timezone(timedelta(hours=-3))


def agora() -> datetime:
    return datetime.now(BRASILIA)


def hoje() -> date:
    return agora().date()
