"""Envio para o Telegram (mesmo jeito do PromoHunter: robô do BotFather + canal ou grupo)."""
from datetime import date
from html import escape
from typing import List

import requests

from app.config import settings
from app.models import Categoria, PecaRanking

API = "https://api.telegram.org/bot{token}/{metodo}"
LIMITE_TEXTO = 4000  # o Telegram aceita até 4096 caracteres por mensagem

TENDENCIAS = {"subindo": "📈 subindo", "estavel": "➡️ estável", "caindo": "📉 caindo",
              "acompanhando": "🆕 acompanhando"}


def brl(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def numero(valor: int) -> str:
    return f"{valor:,}".replace(",", ".")


def _cortar(texto: str, tamanho: int) -> str:
    return texto if len(texto) <= tamanho else texto[: tamanho - 1].rstrip() + "…"


def formatar_relatorio(categorias: List[Categoria], pecas: List[PecaRanking], dias: int,
                       hoje: date, max_categorias: int = 5, max_pecas: int = 10) -> str:
    """Relatório em HTML (formato aceito pelo Telegram)."""
    tem_historico = any(p.vendas_periodo is not None for p in pecas)
    linhas = [f"🧩 <b>TOPPEÇAS 3D · o que mais vende na Shopee</b>", f"📅 {hoje.strftime('%d/%m/%Y')}", ""]

    if categorias:
        titulo = f"últimos {dias} dias" if tem_historico else "total de vendas"
        linhas.append(f"🏆 <b>Tipos de peça que mais vendem</b> ({titulo})")
        for i, c in enumerate(categorias[:max_categorias], 1):
            vendas = c.vendas_periodo if tem_historico and c.vendas_periodo is not None else c.vendidos_total
            preco = f" · preço comum {brl(c.preco_mediano)}" if c.preco_mediano else ""
            linhas.append(f"{i}. {escape(c.busca)}: <b>{numero(vendas)}</b> vendas{preco}")
        linhas.append("")

    if pecas:
        titulo = f"Peças que mais venderam nos últimos {dias} dias" if tem_historico else "Peças mais vendidas"
        linhas.append(f"🔥 <b>{titulo}</b>")
        for i, p in enumerate(pecas[:max_pecas], 1):
            if tem_historico and p.vendas_periodo is not None:
                vendas = f"{numero(p.vendas_periodo)} vendas em {p.dias_observados} dia(s) · total {numero(p.vendidos)}"
            else:
                vendas = f"{numero(p.vendidos)} vendidos"
            nota = f" · ⭐ {p.avaliacao:.1f}".replace(".", ",") if p.avaliacao else ""
            link = f' · <a href="{escape(p.link, quote=True)}">ver</a>' if p.link else ""
            linhas.append(f"{i}. {escape(_cortar(p.titulo, 70))}")
            linhas.append(f"   📦 {vendas}{nota} · {brl(p.preco)} · {TENDENCIAS.get(p.tendencia, p.tendencia)}{link}")
        linhas.append("")

    if not tem_historico:
        linhas.append("ℹ️ O histórico começou agora. A partir de amanhã aparecem as vendas do período e a tendência.")
    if not categorias and not pecas:
        linhas.append("Nenhuma peça 3D encontrada nesta rodada.")
    return "\n".join(linhas).strip()


def dividir(texto: str, limite: int = LIMITE_TEXTO) -> List[str]:
    """Quebra um texto longo em partes, sempre no fim de uma linha."""
    partes, atual = [], ""
    for linha in texto.split("\n"):
        if atual and len(atual) + len(linha) + 1 > limite:
            partes.append(atual)
            atual = ""
        atual = f"{atual}\n{linha}" if atual else linha
    if atual:
        partes.append(atual)
    return partes


DICAS = {
    "chat not found": "o TELEGRAM_CHAT_ID não corresponde a um canal ou grupo. Confira o link do canal "
                      "(ex.: t.me/meu_canal) e não use o nome do robô nem um link de convite privado",
    "unauthorized": "o TELEGRAM_BOT_TOKEN está errado ou foi trocado no /revoke",
    "not enough rights": "o robô não é administrador do canal com permissão de publicar",
    "bot is not a member": "o robô não foi adicionado ao canal",
}


def _explicar(erro: str) -> str:
    for trecho, dica in DICAS.items():
        if trecho in erro.lower():
            return f"{erro} → {dica}"
    return erro


def _chamar(metodo: str, dados: dict) -> dict:
    r = requests.post(API.format(token=settings.telegram_bot_token, metodo=metodo), json=dados, timeout=15)
    resposta = r.json() if r.content else {}
    if not resposta.get("ok"):
        raise RuntimeError(_explicar(resposta.get("description") or f"HTTP {r.status_code}"))
    return resposta


def enviar_telegram(texto: str) -> dict:
    """Posta no canal/grupo configurado. Texto longo vai em mais de uma mensagem."""
    if not settings.telegram_configurado:
        return {"ok": False, "erro": "Telegram não configurado (TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID)"}
    try:
        for parte in dividir(texto):
            _chamar("sendMessage", {"chat_id": settings.telegram_destino, "text": parte,
                                    "parse_mode": "HTML", "disable_web_page_preview": True})
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "erro": str(e)}
