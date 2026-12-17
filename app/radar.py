"""
Robô do TopPeças 3D: lê o monitoramento.yml, busca as peças 3D na Shopee (API de Afiliados),
anota as vendas e manda o resultado no Telegram.

Roda sozinho no GitHub Actions a cada 30 minutos (.github/workflows/radar.yml), mas também
pode rodar no computador:  python -m app.radar
Com SIMULAR=true ele só mostra a mensagem, sem postar.

A cada rodada:
  1. busca cada termo do monitoramento.yml, já ordenado pelos MAIS VENDIDOS
  2. fica só com peças impressas em 3D (tira impressora, filamento, caneta 3D...)
  3. anota o total de vendas de cada peça (dados/historico.json)
  4. compara com a rodada anterior: quais peças venderam nesses 30 minutos
  5. manda no Telegram; uma vez por dia (hora em relatorio_do_dia) vai o ranking completo
"""
import json
import logging
import os
import sys
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import yaml
from pydantic import BaseModel, Field, field_validator

from app import historico
from app.config import settings
from app.filtro import e_peca_3d
from app.models import Peca
from app.ranking import montar_ranking, resumo_categorias
from app.services import shopee
from app.services.telegram import brl, enviar_telegram, formatar_relatorio, numero

log = logging.getLogger("radar")
from app.tempo import BRASILIA  # noqa: E402
ESTADO = "estado.json"
RANKING = "ranking.json"
RELATORIO = "relatorio.md"


# ---- Formato do monitoramento.yml ------------------------------------------------

class Busca(BaseModel):
    termo: str = Field(min_length=2)
    paginas: int = Field(1, ge=1, le=10)  # cada página = até 50 produtos = 1 chamada na API


class Filtro(BaseModel):
    exigir: List[str] = ["3d", "impress"]
    excluir: List[str] = []
    vendidos_min: int = Field(0, ge=0)


class TelegramCfg(BaseModel):
    enviar: bool = True
    pecas: int = Field(10, ge=1, le=30)
    categorias: int = Field(5, ge=0, le=20)
    so_quando_vender: bool = True  # a cada 30 min, só manda se alguma peça vendeu desde a última rodada
    relatorio_do_dia: Optional[int] = Field(8, ge=0, le=23)  # hora (Brasília) do ranking completo


class Monitoramento(BaseModel):
    dias: int = Field(7, ge=1, le=60)  # período do ranking ("vendas nos últimos N dias")
    buscas: List[Busca]
    filtro: Filtro = Filtro()
    telegram: TelegramCfg = TelegramCfg()

    @field_validator("buscas", mode="before")
    @classmethod
    def aceita_texto(cls, valor):
        return [{"termo": v} if isinstance(v, str) else v for v in valor or []]


def carregar(caminho: Optional[Path] = None) -> Monitoramento:
    caminho = caminho or settings.monitoramento
    with open(caminho, encoding="utf-8") as f:
        return Monitoramento(**(yaml.safe_load(f) or {}))


# ---- Estado entre rodadas ---------------------------------------------------------

def _ler_json(nome: str) -> dict:
    arquivo = settings.data_dir / nome
    try:
        with open(arquivo, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _salvar_json(nome: str, dados, indent=None):
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    with open(settings.data_dir / nome, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=indent, default=str)


# ---- Coleta -----------------------------------------------------------------------

def coletar(cfg: Monitoramento, buscar: Callable = shopee.buscar_pecas) -> Tuple[List[Peca], List[str]]:
    """Busca todos os termos, junta as peças repetidas e aplica o filtro de peça 3D."""
    pecas: Dict[str, Peca] = {}
    avisos, falhas = [], 0
    for b in cfg.buscas:
        try:
            achadas = buscar(b.termo, b.paginas)
        except Exception as e:  # uma busca com erro não derruba as outras
            falhas += 1
            avisos.append(f"{b.termo}: {e}")
            continue
        aceitas = 0
        for p in achadas:
            if not e_peca_3d(p.titulo, cfg.filtro.exigir, cfg.filtro.excluir) or p.vendidos < cfg.filtro.vendidos_min:
                continue
            aceitas += 1
            if p.item_id in pecas:
                pecas[p.item_id].buscas = sorted(set(pecas[p.item_id].buscas) | {b.termo})
            else:
                pecas[p.item_id] = p.model_copy(update={"buscas": [b.termo]})
        log.info("[%s] %d produtos, %d peças 3D", b.termo, len(achadas), aceitas)
    if cfg.buscas and falhas == len(cfg.buscas):
        raise RuntimeError("Todas as buscas falharam: " + " | ".join(avisos))
    return list(pecas.values()), avisos


def vendas_desde_ultima(pecas: List[Peca], anterior: Dict[str, int]) -> List[Tuple[Peca, int]]:
    """Peças que ganharam vendas desde a rodada anterior, da que mais vendeu para a que menos vendeu."""
    novas = [(p, p.vendidos - anterior[p.item_id]) for p in pecas if p.item_id in anterior]
    novas = [(p, d) for p, d in novas if d > 0]
    return sorted(novas, key=lambda x: (x[1], x[0].vendidos), reverse=True)


def formatar_rapida(vendas: List[Tuple[Peca, int]], minutos: Optional[int], agora: datetime, max_pecas: int) -> str:
    quando = f"nos últimos {minutos} min" if minutos else "desde a última conferência"
    linhas = [f"⏱️ <b>TOPPEÇAS 3D</b> · {agora.strftime('%d/%m %H:%M')}", f"Peças 3D que venderam {quando}:", ""]
    for i, (p, d) in enumerate(vendas[:max_pecas], 1):
        titulo = p.titulo if len(p.titulo) <= 70 else p.titulo[:69].rstrip() + "…"
        link = f' · <a href="{escape(p.link, quote=True)}">ver</a>' if p.link else ""
        linhas.append(f"{i}. {escape(titulo)}")
        linhas.append(f"   🛒 <b>+{numero(d)}</b> · total {numero(p.vendidos)} · {brl(p.preco)}{link}")
    if not vendas:
        linhas.append("Nenhuma venda nova registrada pela Shopee nesse intervalo.")
    return "\n".join(linhas)


def escrever_relatorio_md(texto_html: str, caminho: Path):
    """Versão em Markdown do relatório (para ver no GitHub e no resumo da execução)."""
    import re
    texto = re.sub(r'<a href="([^"]+)">([^<]+)</a>', r"[\2](\1)", texto_html)
    texto = re.sub(r"</?b>", "**", texto)
    texto = re.sub(r"<[^>]+>", "", texto)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">") + "\n", encoding="utf-8")


# ---- Rodada -----------------------------------------------------------------------

def rodar(simular: bool = False, completo: Optional[bool] = None, agora: Optional[datetime] = None,
          buscar: Callable = shopee.buscar_pecas, cfg: Optional[Monitoramento] = None) -> dict:
    """Uma rodada completa. Devolve um resumo (usado pelos testes e pela rota /api/radar/rodar)."""
    cfg = cfg or carregar()
    agora = agora or datetime.now(BRASILIA)
    hoje = agora.date()
    resumo = {"pecas": 0, "avisos": [], "mensagens": [], "telegram": []}

    if settings.demo:
        dados = historico.ler()
        pecas: List[Peca] = []
        resumo["avisos"].append("Modo demonstração: dados de exemplo, nada foi buscado na Shopee.")
        simular = True
    else:
        if not settings.shopee_configurada:
            resumo["avisos"].append("Faltam SHOPEE_APP_ID e SHOPEE_SECRET (API de Afiliados da Shopee). "
                                    "Veja o passo a passo no README.")
            return resumo
        pecas, avisos = coletar(cfg, buscar)
        resumo["avisos"].extend(avisos)
        dados = historico.registrar(pecas, hoje)
    resumo["pecas"] = len(pecas) or len(dados)

    estado = _ler_json(ESTADO)
    ranking = montar_ranking(dados, hoje, cfg.dias, "periodo", limite=50)
    categorias = resumo_categorias(dados, hoje, cfg.dias)
    relatorio = formatar_relatorio(categorias, ranking, cfg.dias, hoje, cfg.telegram.categorias, cfg.telegram.pecas)

    # 1) mensagem rápida: o que vendeu desde a rodada anterior
    anterior = (estado.get("ultima_leitura") or {}).get("vendidos") or {}
    vendas = vendas_desde_ultima(pecas, anterior) if anterior else []
    minutos = None
    if estado.get("ultima_leitura", {}).get("em"):
        try:
            minutos = round((agora - datetime.fromisoformat(estado["ultima_leitura"]["em"])).total_seconds() / 60)
        except ValueError:
            minutos = None
    if pecas and anterior and (vendas or not cfg.telegram.so_quando_vender):
        resumo["mensagens"].append(formatar_rapida(vendas, minutos, agora, cfg.telegram.pecas))

    # 2) ranking completo: uma vez por dia, na hora marcada (ou na primeira rodada, ou quando pedido)
    hora_certa = cfg.telegram.relatorio_do_dia is not None and agora.hour >= cfg.telegram.relatorio_do_dia
    if completo is None:
        completo = (not anterior) or (hora_certa and estado.get("relatorio_em") != hoje.isoformat())
    if completo:
        resumo["mensagens"].append(relatorio)

    # 3) envia
    if cfg.telegram.enviar and not simular:
        for msg in resumo["mensagens"]:
            envio = enviar_telegram(msg)
            resumo["telegram"].append(envio)
            if not envio["ok"]:
                resumo["avisos"].append(f"Telegram: {envio['erro']}")
        # o da primeira rodada (de madrugada, por exemplo) não conta como o "do dia"
        if completo and hora_certa and all(e["ok"] for e in resumo["telegram"]):
            estado["relatorio_em"] = hoje.isoformat()

    # 4) guarda o estado para a próxima rodada
    if not settings.demo:
        if pecas:
            estado["ultima_leitura"] = {"em": agora.isoformat(), "vendidos": {p.item_id: p.vendidos for p in pecas}}
        _salvar_json(ESTADO, estado)
        _salvar_json(RANKING, {"atualizado_em": agora.isoformat(), "dias": cfg.dias,
                               "categorias": [c.model_dump() for c in categorias],
                               "pecas": [p.model_dump() for p in ranking]}, indent=1)
        escrever_relatorio_md(relatorio, settings.data_dir / RELATORIO)
    return resumo


def testar_telegram(agora: Optional[datetime] = None) -> dict:
    """Manda uma mensagem curta só para conferir se o robô consegue postar no canal."""
    agora = agora or datetime.now(BRASILIA)
    texto = ("✅ <b>Teste do TopPeças 3D</b>\n"
             f"O robô conseguiu postar aqui em {agora.strftime('%d/%m/%Y às %H:%M')} (Brasília).\n"
             "Os avisos das peças 3D mais vendidas começam quando as chaves da Shopee estiverem salvas.")
    return enviar_telegram(texto)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if os.getenv("TESTAR_TELEGRAM", "").lower() == "true":
        envio = testar_telegram()
        if envio["ok"]:
            print("Mensagem de teste enviada ao Telegram.")
            return
        log.error("Teste do Telegram falhou: %s", envio["erro"])
        sys.exit(1)
    simular = os.getenv("SIMULAR", "").lower() == "true"
    pedido = os.getenv("RELATORIO_COMPLETO", "").lower()
    completo = True if pedido == "true" else None
    try:
        resumo = rodar(simular=simular, completo=completo)
    except Exception as e:
        log.error("Rodada falhou: %s", e)
        sys.exit(1)
    for aviso in resumo["avisos"]:
        log.warning(aviso)
    for msg in resumo["mensagens"]:
        print("\n" + "-" * 60 + "\n" + msg)
    if not resumo["mensagens"]:
        print("Nada para enviar nesta rodada.")
    resumo_github = os.getenv("GITHUB_STEP_SUMMARY")
    if resumo_github and (settings.data_dir / RELATORIO).exists():
        with open(resumo_github, "a", encoding="utf-8") as f:
            f.write((settings.data_dir / RELATORIO).read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
